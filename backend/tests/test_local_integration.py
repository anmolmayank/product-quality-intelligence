import hashlib
import importlib.util
import json
import struct
import subprocess
import sys
import textwrap
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from pathlib import Path
from typing import cast
from urllib.error import URLError
from urllib.request import urlopen

import pytest
from fastapi import HTTPException
from sqlalchemy import Engine, func, select
from sqlalchemy.orm import Session

import app.services.root_cause as root_cause_service
from app.api.v1.endpoints import semantic as semantic_endpoint
from app.core.config import get_settings
from app.db.base import Base
from app.db.session import create_db_engine
from app.models import (
    CapaAction,
    ClusterMembership,
    DefectCluster,
    RecordEmbedding,
    RiskAssessment,
    RootCauseAnalysis,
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
from app.services.capa import create_capa_action, update_capa_action
from app.services.ingestion.batch_service import UploadedCSV, process_upload_batch
from app.services.risk import assess_risk
from app.services.root_cause import (
    analyze_root_cause,
    review_root_cause_analysis,
)
from app.services.semantic.clustering import cluster_embedded_records
from app.services.semantic.embeddings import (
    EmbeddingUnavailable,
    FaissWorkerError,
    SentenceTransformerEmbedder,
    _faiss_search,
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
    if (
        importlib.util.find_spec("numpy") is None
        or importlib.util.find_spec("faiss") is None
    ):
        pytest.skip("NumPy and FAISS CPU are required for local embedding integration")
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
) -> None:
    if (
        importlib.util.find_spec("faiss") is None
        or importlib.util.find_spec("numpy") is None
    ):
        pytest.skip("FAISS CPU and NumPy are required for the index round-trip")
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
        inode_before_load = index_files[0].stat().st_ino
        second_search = search_similar_records(session, records[0].id, top_k=2)
        assert second_search.results[0].source_record_id == records[1].id
        assert index_files[0].stat().st_ino == inode_before_load


def _worker_vectors(swapped: bool) -> list[list[float]]:
    first = [0.0] * 384
    second = [0.0] * 384
    first[0] = 1.0
    second[1] = 1.0
    return [second, first] if swapped else [first, second]


def _require_faiss_worker_dependencies() -> None:
    if (
        importlib.util.find_spec("faiss") is None
        or importlib.util.find_spec("numpy") is None
    ):
        pytest.skip("FAISS CPU and NumPy are required for worker persistence tests")


def _vector_fingerprint_for_test(vectors: list[list[float]]) -> str:
    payload = len(vectors).to_bytes(8, "little")
    payload += len(vectors[0]).to_bytes(8, "little")
    payload += b"".join(
        struct.pack("<f", value)
        for vector in vectors
        for value in vector
    )
    return hashlib.sha256(payload).hexdigest()


def _run_faiss_search(vectors: list[list[float]]) -> list[tuple[int, float]]:
    results = _faiss_search(
        "pqi-worker-hardening-test",
        384,
        [101, 102],
        vectors,
        [1.0] + [0.0] * 383,
        999,
        1,
    )
    assert results is not None
    return results


def test_faiss_worker_serializes_concurrent_rebuilds(
    engine: Engine,
) -> None:
    _require_faiss_worker_dependencies()
    settings = get_settings()
    vectors = [_worker_vectors(swapped) for swapped in (False, True, False)]

    with ThreadPoolExecutor(max_workers=3) as executor:
        results = list(executor.map(_run_faiss_search, vectors))

    assert [result[0][0] for result in results] == [101, 102, 101]
    _run_faiss_search(vectors[-1])
    manifest_path = next(settings.VECTOR_INDEX_DIRECTORY.glob("pqi-*.json"))
    metadata = json.loads(manifest_path.read_text(encoding="utf-8"))
    assert metadata["vector_fingerprint"] == _vector_fingerprint_for_test(vectors[-1])
    assert (settings.VECTOR_INDEX_DIRECTORY / metadata["index_filename"]).is_file()


def test_faiss_worker_rebuilds_when_vectors_change_but_ids_do_not(
    engine: Engine,
) -> None:
    _require_faiss_worker_dependencies()
    settings = get_settings()
    original_vectors = _worker_vectors(False)
    changed_vectors = _worker_vectors(True)

    assert _run_faiss_search(original_vectors)[0][0] == 101
    assert _run_faiss_search(changed_vectors)[0][0] == 102

    manifest_path = next(settings.VECTOR_INDEX_DIRECTORY.glob("pqi-*.json"))
    metadata = json.loads(manifest_path.read_text(encoding="utf-8"))
    assert metadata["vector_fingerprint"] == _vector_fingerprint_for_test(
        changed_vectors
    )
    assert len(list(settings.VECTOR_INDEX_DIRECTORY.glob("*.faiss"))) == 2


def test_faiss_worker_failed_manifest_publish_keeps_previous_generation_recoverable(
    engine: Engine,
) -> None:
    _require_faiss_worker_dependencies()
    settings = get_settings()
    request_base = {
        "model_name": "pqi-publication-recovery-test",
        "dimension": 384,
        "record_ids": [101, 102],
        "query_vector": [1.0] + [0.0] * 383,
        "query_record_id": 999,
        "top_k": 1,
        "index_directory": str(settings.VECTOR_INDEX_DIRECTORY.resolve()),
    }
    script = textwrap.dedent(
        """
        import json
        import sys
        from pathlib import Path
        import app.services.semantic.faiss_worker as worker

        payload = json.load(sys.stdin)
        first = worker.FaissSearchRequest.model_validate(payload["first"])
        second = worker.FaissSearchRequest.model_validate(payload["second"])
        worker.run_worker(first)
        manifest = worker._manifest_path(first.index_directory, first.model_name)
        original_manifest = manifest.read_bytes()
        original_replace = worker.os.replace

        def fail_manifest_publish(source, destination):
            if Path(destination) == manifest:
                raise OSError("simulated manifest publication failure")
            return original_replace(source, destination)

        worker.os.replace = fail_manifest_publish
        try:
            worker.run_worker(second)
        except OSError:
            pass
        else:
            raise AssertionError("manifest publication failure was not raised")
        if manifest.read_bytes() != original_manifest:
            raise AssertionError("previous manifest was not preserved")

        worker.os.replace = original_replace
        result = worker.run_worker(second)
        if result["results"][0]["record_id"] != 102:
            raise AssertionError("new vector generation was not recovered")
        """
    )
    first_request = {
        **request_base,
        "vectors": _worker_vectors(False),
    }
    second_request = {
        **request_base,
        "vectors": _worker_vectors(True),
    }
    completed = subprocess.run(
        [sys.executable, "-c", script],
        input=json.dumps({"first": first_request, "second": second_request}),
        capture_output=True,
        check=False,
        cwd=Path(__file__).resolve().parents[1],
        text=True,
        timeout=60,
    )

    assert completed.returncode == 0, completed.stderr


def test_similarity_endpoint_returns_controlled_error_for_faiss_worker_failure(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def fail_search(*_args: object, **_kwargs: object) -> None:
        raise FaissWorkerError("FAISS worker failed: controlled test failure")

    monkeypatch.setattr(semantic_endpoint, "search_similar_records", fail_search)

    with pytest.raises(HTTPException) as exception:
        semantic_endpoint.find_similar_records(1, session=cast(Session, None))

    assert exception.value.status_code == 503
    assert exception.value.detail == "FAISS worker failed: controlled test failure"


def test_real_local_embeddings_persist_faiss_and_complete_quality_workflow(
    engine: Engine,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    embedder = _require_local_embedding_model()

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
        inode_before_load = index_files[0].stat().st_ino
        second_search = search_similar_records(session, record_ids[0], top_k=2)
        assert second_search.results[0].source_record_id == record_ids[1]
        assert index_files[0].stat().st_ino == inode_before_load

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
