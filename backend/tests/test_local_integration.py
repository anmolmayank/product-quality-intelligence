import json
from collections.abc import Iterator
from datetime import date, timedelta
from pathlib import Path
from urllib.error import URLError
from urllib.request import urlopen

import pytest
from sqlalchemy import Engine, func, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.db.base import Base
from app.db.session import create_db_engine
from app.models import (
    CapaAction,
    ClusterMembership,
    DefectCluster,
    RecordEmbedding,
    RootCauseAnalysis,
    RiskAssessment,
    SourceFile,
    SourceRecord,
    UploadBatch,
)
from app.schemas.quality import (
    CapaActionCreate,
    CapaActionUpdate,
    GeneratedRootCause,
    RootCauseRequest,
    RootCauseReviewRequest,
)
import app.services.root_cause as root_cause_service
from app.services.capa import create_capa_action, update_capa_action
from app.services.ingestion.batch_service import UploadedCSV, process_upload_batch
from app.services.root_cause import (
    analyze_root_cause,
    review_root_cause_analysis,
)
from app.services.risk import assess_risk
from app.services.semantic.clustering import cluster_embedded_records
from app.services.semantic.embeddings import (
    EmbeddingUnavailable,
    SentenceTransformerEmbedder,
    generate_embeddings,
    get_embedder,
    search_similar_records,
)


@pytest.fixture
def engine(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> Iterator[Engine]:
    monkeypatch.setenv("UPLOAD_DIRECTORY", str(tmp_path / "uploads"))
    monkeypatch.setenv("VECTOR_INDEX_DIRECTORY", str(tmp_path / "indexes"))
    get_settings.cache_clear()
    get_embedder.cache_clear()
    database_engine = create_db_engine(f"sqlite:///{tmp_path / 'local-integration.db'}")
    Base.metadata.create_all(database_engine)
    yield database_engine
    database_engine.dispose()
    get_embedder.cache_clear()
    get_settings.cache_clear()


def _require_local_embedding_model() -> SentenceTransformerEmbedder:
    pytest.importorskip("sentence_transformers")
    pytest.importorskip("numpy")
    pytest.importorskip("faiss")
    huggingface_hub = pytest.importorskip("huggingface_hub")
    cached_config = huggingface_hub.try_to_load_from_cache(
        "sentence-transformers/all-MiniLM-L6-v2",
        "config.json",
    )
    if not isinstance(cached_config, str):
        pytest.skip("all-MiniLM-L6-v2 weights are not cached locally")
    embedder = SentenceTransformerEmbedder("all-MiniLM-L6-v2", 384)
    try:
        embedder.embed(["PQI local model availability probe"])
    except EmbeddingUnavailable as error:
        pytest.skip(str(error))
    return embedder


def test_faiss_index_persists_loads_and_returns_cosine_neighbors(
    engine: Engine,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    faiss_module = pytest.importorskip("faiss")
    pytest.importorskip("numpy")
    settings = get_settings()

    with Session(engine) as session:
        batch = UploadBatch(batch_reference="faiss-round-trip")
        source_file = SourceFile(
            upload_batch=batch,
            original_filename="faiss.csv",
            stored_filename="faiss-upload",
            source_type="defect_report",
            total_records=3,
            valid_records=3,
            rejected_records=0,
        )
        session.add(source_file)
        session.flush()
        records = [
            SourceRecord(
                source_file=source_file,
                row_number=index + 1,
                record_type="defect_report",
                original_description=f"FAISS test record {index}",
                normalized_description=f"faiss test record {index}",
                content_fingerprint=f"{index + 1:064x}",
            )
            for index in range(3)
        ]
        session.add_all(records)
        session.flush()
        query_vector = [0.0] * settings.EMBEDDING_DIMENSION
        query_vector[0] = 1.0
        nearby_vector = [0.0] * settings.EMBEDDING_DIMENSION
        nearby_vector[0] = 0.99
        nearby_vector[1] = 0.1
        nearby_norm = sum(value * value for value in nearby_vector) ** 0.5
        nearby_vector = [value / nearby_norm for value in nearby_vector]
        distant_vector = [0.0] * settings.EMBEDDING_DIMENSION
        distant_vector[0] = -1.0
        session.add_all(
            [
                RecordEmbedding(
                    source_record_id=records[0].id,
                    model_name=settings.EMBEDDING_MODEL,
                    dimension=settings.EMBEDDING_DIMENSION,
                    vector_json=query_vector,
                ),
                RecordEmbedding(
                    source_record_id=records[1].id,
                    model_name=settings.EMBEDDING_MODEL,
                    dimension=settings.EMBEDDING_DIMENSION,
                    vector_json=nearby_vector,
                ),
                RecordEmbedding(
                    source_record_id=records[2].id,
                    model_name=settings.EMBEDDING_MODEL,
                    dimension=settings.EMBEDDING_DIMENSION,
                    vector_json=distant_vector,
                ),
            ]
        )
        session.commit()

        first_search = search_similar_records(session, records[0].id, top_k=2)
        assert first_search.retrieval_method == "faiss_persisted_flat_inner_product"
        assert first_search.results[0].source_record_id == records[1].id
        assert first_search.results[0].similarity_score > 0.98
        index_files = list(settings.VECTOR_INDEX_DIRECTORY.glob("*.faiss"))
        metadata_files = list(settings.VECTOR_INDEX_DIRECTORY.glob("*.json"))
        assert len(index_files) == len(metadata_files) == 1

        read_index = faiss_module.read_index
        loaded_paths: list[str] = []

        def count_index_load(path: str) -> object:
            loaded_paths.append(path)
            return read_index(path)

        monkeypatch.setattr(faiss_module, "read_index", count_index_load)
        second_search = search_similar_records(session, records[0].id, top_k=2)
        assert loaded_paths == [str(index_files[0])]
        assert second_search.results[0].source_record_id == records[1].id


def test_real_local_embeddings_persist_faiss_and_complete_quality_workflow(
    engine: Engine,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    embedder = _require_local_embedding_model()
    faiss_module = pytest.importorskip("faiss")

    csv_content = (
        "external_record_id,description,severity,customer_impact,business_impact\n"
        "P-1,Pump seal leaks under pressure,high,4,4\n"
        "P-2,Pump seal leaks under pressure,high,4,4\n"
        "P-3,Coffee maker screen stays blank,medium,2,2\n"
    ).encode("utf-8")

    with Session(engine) as session:
        batch = process_upload_batch(
            session,
            [
                UploadedCSV(
                    original_filename="local-integration.csv",
                    source_type="defect_report",
                    content=csv_content,
                    content_type="text/csv",
                )
            ],
        )
        assert batch.files[0].valid_records == 3
        records = session.scalars(
            select(SourceRecord).order_by(SourceRecord.id)
        ).all()
        assert records[0].original_description == "Pump seal leaks under pressure"
        assert records[0].normalized_description == "pump seal leaks under pressure"
        assert records[0].source_data == (
            '{"external_record_id": "P-1", "description": '
            '"Pump seal leaks under pressure", "severity": "high", '
            '"customer_impact": "4", "business_impact": "4"}'
        )
        record_ids = [record.id for record in records]

        generated = generate_embeddings(session, embedder=embedder)
        assert generated.requested_records == 3
        assert generated.embedded_records == 3
        vectors = session.scalars(
            select(RecordEmbedding).order_by(RecordEmbedding.source_record_id)
        ).all()
        assert [vector.dimension for vector in vectors] == [384, 384, 384]
        assert all(
            abs(sum(value * value for value in vector.vector_json) ** 0.5 - 1) < 1e-3
            for vector in vectors
        )

        first_search = search_similar_records(session, record_ids[0], top_k=2)
        assert first_search.retrieval_method == "faiss_persisted_flat_inner_product"
        assert first_search.results[0].source_record_id == record_ids[1]
        assert first_search.results[0].similarity_score > 0.999
        assert first_search.elapsed_ms >= 0

        settings = get_settings()
        index_files = list(settings.VECTOR_INDEX_DIRECTORY.glob("*.faiss"))
        metadata_files = list(settings.VECTOR_INDEX_DIRECTORY.glob("*.json"))
        assert len(index_files) == len(metadata_files) == 1
        read_index = faiss_module.read_index
        loaded_paths: list[str] = []

        def count_index_load(path: str) -> object:
            loaded_paths.append(path)
            return read_index(path)

        monkeypatch.setattr(faiss_module, "read_index", count_index_load)
        second_search = search_similar_records(session, record_ids[0], top_k=2)
        assert loaded_paths == [str(index_files[0])]
        assert second_search.results[0].source_record_id == record_ids[1]
        monkeypatch.setattr(faiss_module, "read_index", read_index)

        clustering = cluster_embedded_records(session, epsilon=0.1, min_samples=2)
        assert clustering.clustered_records >= 2
        assert clustering.clusters_created >= 1
        memberships = session.scalars(
            select(ClusterMembership).where(
                ClusterMembership.source_record_id.in_(record_ids[:2])
            )
        ).all()
        assert {membership.source_record_id for membership in memberships} == set(
            record_ids[:2]
        )

        assessment = assess_risk(session, source_record_id=record_ids[0])
        assert assessment.frequency == 2
        assert assessment.safety_escalation is False
        assert assessment.risk_score > 0

        def generated_cause(_prompt: str) -> GeneratedRootCause:
            return GeneratedRootCause(
                evidence_sufficient=True,
                root_cause_assessment="The records support inconsistent seal seating.",
                paths=[
                    {
                        "path_number": 1,
                        "steps": [
                            {
                                "why_number": 1,
                                "answer": "The seal was not seated consistently.",
                                "conclusion_type": "inference",
                                "evidence_record_ids": record_ids[:2],
                            }
                        ],
                    }
                ],
            )

        monkeypatch.setattr(
            root_cause_service,
            "_generate_locally",
            generated_cause,
        )
        analysis = analyze_root_cause(
            session,
            RootCauseRequest(
                source_record_id=record_ids[0],
                problem_statement="Recurring pump seal leak",
            ),
        )
        assert analysis.status == "pending_review"
        assert analysis.evidence_record_ids == record_ids[:2]
        assert analysis.steps[0].evidence_record_ids == record_ids[:2]

        reviewed = review_root_cause_analysis(
            session,
            analysis.id,
            RootCauseReviewRequest(
                decision="approved",
                reviewer="Integration test reviewer",
            ),
        )
        assert reviewed is not None
        assert reviewed.status == "approved"

        action = create_capa_action(
            session,
            analysis.id,
            CapaActionCreate(
                action_type="corrective",
                title="Control pump seal seating",
                description="Add a verified seal seating step to assembly.",
                owner="Quality Engineering",
                priority="high",
                due_date=date.today() + timedelta(days=30),
                success_criteria="No seal leak in two consecutive production lots.",
            ),
        )
        assert action is not None
        for next_status in ("open", "in_progress", "implemented"):
            action = update_capa_action(
                session,
                action.id,
                CapaActionUpdate(
                    status=next_status,
                    changed_by="Quality Engineering",
                ),
            )
            assert action is not None
        action = update_capa_action(
            session,
            action.id,
            CapaActionUpdate(
                status="verified",
                changed_by="Quality Engineering",
                verification_evidence="Two consecutive production lots passed.",
            ),
        )
        assert action is not None
        assert action.status == "verified"

    with Session(engine) as session:
        assert session.scalar(select(func.count(SourceRecord.id))) == 3
        assert session.scalar(select(func.count(RecordEmbedding.id))) == 3
        assert session.scalar(select(func.count(DefectCluster.id))) >= 1
        assert session.scalar(select(func.count(RiskAssessment.id))) == 1
        assert session.scalar(select(func.count(RootCauseAnalysis.id))) == 1
        assert session.scalar(select(func.count(CapaAction.id))) == 1
        persisted_records = session.scalars(
            select(SourceRecord).order_by(SourceRecord.id)
        ).all()
        assert persisted_records[0].original_description == (
            "Pump seal leaks under pressure"
        )
        assert '"external_record_id": "P-1"' in persisted_records[0].source_data
        persisted_analysis = session.scalar(select(RootCauseAnalysis))
        assert persisted_analysis is not None
        assert persisted_analysis.evidence_record_ids == record_ids[:2]
        assert persisted_analysis.steps[0].evidence_record_ids == record_ids[:2]


def test_local_ollama_structured_generation_when_service_and_model_are_available() -> None:
    settings = get_settings()
    try:
        with urlopen(
            f"{settings.OLLAMA_BASE_URL.rstrip('/')}/api/tags",
            timeout=2,
        ) as response:
            tags = json.load(response)
    except (OSError, TimeoutError, URLError):
        pytest.skip("Local Ollama is unavailable")

    available_models = {model.get("name") for model in tags.get("models", [])}
    if settings.OLLAMA_MODEL not in available_models:
        pytest.skip(f"Local Ollama model {settings.OLLAMA_MODEL!r} is unavailable")

    from app.services.root_cause import _generate_locally

    result = _generate_locally(
        "No source records are available. Return evidence_sufficient=false, "
        "an insufficient evidence assessment, a short missing_evidence list, "
        "and no causal paths. Do not invent causes."
    )
    assert result.evidence_sufficient is False
    assert result.paths == []
