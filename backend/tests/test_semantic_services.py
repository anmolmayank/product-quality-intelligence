from collections.abc import Iterator
from pathlib import Path

import pytest
from sqlalchemy import Engine
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.db.base import Base
from app.db.session import create_db_engine
from app.models import (
    ClusterMembership,
    DefectCluster,
    RecordEmbedding,
    SourceFile,
    SourceRecord,
    UploadBatch,
)
from app.services.semantic.clustering import cluster_embedded_records
from app.services.semantic.embeddings import (
    EmbeddingUnavailable,
    SentenceTransformerEmbedder,
    generate_embeddings,
    search_similar_records,
)


@pytest.fixture
def engine(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> Iterator[Engine]:
    monkeypatch.setenv("VECTOR_INDEX_DIRECTORY", str(tmp_path / "indexes"))
    get_settings.cache_clear()
    database_engine = create_db_engine(f"sqlite:///{tmp_path / 'semantic.db'}")
    Base.metadata.create_all(database_engine)
    yield database_engine
    database_engine.dispose()
    get_settings.cache_clear()


def _record(
    session: Session,
    source_file: SourceFile,
    row_number: int,
    *,
    duplicate_of_id: int | None = None,
) -> SourceRecord:
    record = SourceRecord(
        source_file=source_file,
        external_record_id=f"ID-{row_number}",
        row_number=row_number,
        record_type="defect_report",
        original_description=f"Pump seal issue {row_number}",
        normalized_description=f"pump seal issue {row_number}",
        content_fingerprint=f"{row_number:064x}",
        duplicate_of_id=duplicate_of_id,
        is_duplicate=duplicate_of_id is not None,
    )
    session.add(record)
    session.flush()
    return record


def _source_file(session: Session) -> SourceFile:
    batch = UploadBatch(batch_reference="semantic-batch")
    source_file = SourceFile(
        upload_batch=batch,
        original_filename="records.csv",
        stored_filename="semantic-upload",
        source_type="defect_report",
        total_records=3,
        valid_records=3,
    )
    session.add_all([batch, source_file])
    session.flush()
    return source_file


class FakeEmbedder:
    def __init__(self, vectors: list[list[float]]) -> None:
        self.vectors = vectors

    def embed(self, texts: list[str]) -> list[list[float]]:
        assert len(texts) == len(self.vectors)
        return self.vectors


def _vector(index: int, value: float = 1.0) -> list[float]:
    vector = [0.0] * get_settings().EMBEDDING_DIMENSION
    vector[index] = value
    return vector


def test_embedding_generation_is_batched_and_skips_duplicate_submissions(
    engine: Engine,
) -> None:
    with Session(engine) as session:
        source_file = _source_file(session)
        first = _record(session, source_file, 1)
        _record(session, source_file, 2, duplicate_of_id=first.id)
        third = _record(session, source_file, 3)
        embedder = FakeEmbedder([_vector(0), _vector(1)])

        result = generate_embeddings(session, embedder=embedder)

        assert result.requested_records == 2
        assert result.embedded_records == 2
        stored = session.query(RecordEmbedding).order_by(RecordEmbedding.id).all()
        assert [embedding.source_record_id for embedding in stored] == [
            first.id,
            third.id,
        ]
        assert all(embedding.dimension == 384 for embedding in stored)


def test_invalid_embedding_dimensions_are_rejected(engine: Engine) -> None:
    with Session(engine) as session:
        source_file = _source_file(session)
        _record(session, source_file, 1)
        with pytest.raises(ValueError, match="dimension"):
            generate_embeddings(session, embedder=FakeEmbedder([[1.0, 0.0]]))


def test_local_embedding_dependencies_fail_explicitly(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setitem(__import__("sys").modules, "sentence_transformers", None)
    with pytest.raises(EmbeddingUnavailable, match="not installed"):
        SentenceTransformerEmbedder("local-only-model", 384).embed(["text"])


def test_empty_embedding_generation_does_not_load_local_model(engine: Engine) -> None:
    with Session(engine) as session:
        result = generate_embeddings(session)

    assert result.requested_records == 0
    assert result.embedded_records == 0
    assert result.elapsed_ms >= 0


def test_similarity_search_uses_persisted_vectors_and_separates_scores(
    engine: Engine,
) -> None:
    settings = get_settings()
    query_vector = _vector(0)
    similar_vector = [0.0] * settings.EMBEDDING_DIMENSION
    similar_vector[0] = 0.99
    similar_vector[1] = 0.1
    norm = sum(value * value for value in similar_vector) ** 0.5
    similar_vector = [value / norm for value in similar_vector]
    distant_vector = _vector(0, -1.0)

    with Session(engine) as session:
        source_file = _source_file(session)
        query_record = _record(session, source_file, 1)
        similar_record = _record(session, source_file, 2)
        distant_record = _record(session, source_file, 3)
        for record, vector in (
            (query_record, query_vector),
            (similar_record, similar_vector),
            (distant_record, distant_vector),
        ):
            session.add(
                RecordEmbedding(
                    source_record_id=record.id,
                    model_name=settings.EMBEDDING_MODEL,
                    dimension=settings.EMBEDDING_DIMENSION,
                    vector_json=vector,
                )
            )
        session.commit()

        results = search_similar_records(session, query_record.id, top_k=5)

        assert results.results[0].source_record_id == similar_record.id
        assert results.results[0].similarity_score > 0.98
        assert results.elapsed_ms >= 0
        assert results.retrieval_method in {
            "faiss_persisted_flat_inner_product",
            "exact_cosine_fallback",
        }


def test_dbscan_clusters_vectors_and_leaves_noise_unclustered(engine: Engine) -> None:
    settings = get_settings()
    first_vector = _vector(0)
    second_vector = [0.0] * settings.EMBEDDING_DIMENSION
    second_vector[0] = 0.99
    second_vector[1] = 0.1
    norm = sum(value * value for value in second_vector) ** 0.5
    second_vector = [value / norm for value in second_vector]
    noise_vector = _vector(0, -1.0)

    with Session(engine) as session:
        source_file = _source_file(session)
        records = [_record(session, source_file, index) for index in (1, 2, 3)]
        for record, vector in zip(
            records,
            (first_vector, second_vector, noise_vector),
            strict=True,
        ):
            session.add(
                RecordEmbedding(
                    source_record_id=record.id,
                    model_name=settings.EMBEDDING_MODEL,
                    dimension=settings.EMBEDDING_DIMENSION,
                    vector_json=vector,
                )
            )
        session.commit()

        result = cluster_embedded_records(session, epsilon=0.05, min_samples=2)

        assert result.clusters_created == 1
        assert result.clustered_records == 2
        assert result.unclustered_records == 1
        cluster = session.query(DefectCluster).one()
        memberships = session.query(ClusterMembership).all()
        assert cluster.member_count == 2
        assert {membership.source_record_id for membership in memberships} == {
            records[0].id,
            records[1].id,
        }
        assert all(0 <= membership.cluster_confidence <= 1 for membership in memberships)
