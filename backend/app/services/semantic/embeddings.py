"""Lazy local sentence embedding and vector retrieval services."""

import hashlib
import importlib
import json
import math
import os
import time
from functools import lru_cache
from pathlib import Path
from typing import Protocol, cast
from uuid import uuid4

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models import RecordEmbedding, SourceRecord
from app.schemas.semantic import (
    EmbeddingGenerationResponse,
    SimilarRecord,
    SimilaritySearchResponse,
)


class EmbeddingUnavailable(RuntimeError):
    """Raised when local embedding dependencies or model weights are unavailable."""


class TextEmbedder(Protocol):
    def embed(self, texts: list[str]) -> list[list[float]]: ...


class SentenceTransformerEmbedder:
    """Loads a local-only Sentence Transformer on first use."""

    def __init__(self, model_name: str, dimension: int) -> None:
        self.model_name = model_name
        self.dimension = dimension
        self._model: object | None = None

    def _load_model(self) -> object:
        if self._model is not None:
            return self._model
        try:
            module = importlib.import_module("sentence_transformers")
        except ImportError as error:
            raise EmbeddingUnavailable(
                "Sentence Transformers is not installed; no embedding model was run"
            ) from error
        model_type = getattr(module, "SentenceTransformer")
        try:
            self._model = model_type(self.model_name, local_files_only=True)
        except (OSError, ValueError) as error:
            raise EmbeddingUnavailable(
                f"Local embedding model {self.model_name!r} is unavailable"
            ) from error
        return self._model

    def embed(self, texts: list[str]) -> list[list[float]]:
        model = self._load_model()
        encode = getattr(model, "encode")
        encoded = encode(
            texts,
            convert_to_numpy=True,
            normalize_embeddings=True,
            show_progress_bar=False,
        )
        if hasattr(encoded, "tolist"):
            vectors = encoded.tolist()
        else:
            vectors = encoded

        result: list[list[float]] = []
        for vector in vectors:
            values = [float(value) for value in vector]
            if len(values) != self.dimension:
                raise ValueError(
                    f"Embedding dimension must be {self.dimension}, "
                    f"received {len(values)}"
                )
            if not all(math.isfinite(value) for value in values):
                raise ValueError("Embeddings must contain only finite numbers")
            norm = math.sqrt(sum(value * value for value in values))
            if norm == 0:
                raise ValueError("Embedding vectors must not be zero vectors")
            result.append([value / norm for value in values])
        if len(result) != len(texts):
            raise ValueError("Embedding model returned an unexpected number of vectors")
        return result


@lru_cache
def get_embedder() -> SentenceTransformerEmbedder:
    settings = get_settings()
    return SentenceTransformerEmbedder(
        model_name=settings.EMBEDDING_MODEL,
        dimension=settings.EMBEDDING_DIMENSION,
    )


def generate_embeddings(
    session: Session,
    record_ids: list[int] | None = None,
    embedder: TextEmbedder | None = None,
) -> EmbeddingGenerationResponse:
    settings = get_settings()
    selected_embedder = embedder or get_embedder()
    query = select(SourceRecord).where(
        SourceRecord.is_duplicate.is_(False),
        SourceRecord.normalized_description.is_not(None),
    )
    if record_ids is not None:
        unique_ids = sorted(set(record_ids))
        existing_ids = set(
            session.scalars(
                select(SourceRecord.id).where(SourceRecord.id.in_(unique_ids))
            ).all()
        )
        missing_ids = sorted(set(unique_ids) - existing_ids)
        if missing_ids:
            raise LookupError(f"Unknown source record IDs: {missing_ids}")
        query = query.where(SourceRecord.id.in_(unique_ids))

    records = session.scalars(query.order_by(SourceRecord.id)).all()
    prior_embeddings = set(
        session.scalars(
            select(RecordEmbedding.source_record_id).where(
                RecordEmbedding.model_name == settings.EMBEDDING_MODEL
            )
        ).all()
    )
    records_to_embed = [
        record for record in records if record.id not in prior_embeddings
    ]
    started_at = time.perf_counter()
    vectors = (
        selected_embedder.embed(
            [cast(str, record.normalized_description) for record in records_to_embed]
        )
        if records_to_embed
        else []
    )
    if len(vectors) != len(records_to_embed):
        raise ValueError("Embedder returned the wrong number of vectors")

    for record, vector in zip(records_to_embed, vectors, strict=True):
        _validate_vector(vector, settings.EMBEDDING_DIMENSION)
        session.add(
            RecordEmbedding(
                source_record_id=record.id,
                model_name=settings.EMBEDDING_MODEL,
                dimension=settings.EMBEDDING_DIMENSION,
                vector_json=vector,
            )
        )
    session.commit()

    return EmbeddingGenerationResponse(
        model_name=settings.EMBEDDING_MODEL,
        requested_records=len(records),
        embedded_records=len(records_to_embed),
        elapsed_ms=(time.perf_counter() - started_at) * 1000,
    )


def _validate_vector(vector: list[float], expected_dimension: int) -> None:
    if len(vector) != expected_dimension:
        raise ValueError(
            f"Embedding dimension must be {expected_dimension}, received {len(vector)}"
        )
    if not all(math.isfinite(value) for value in vector):
        raise ValueError("Embedding vectors must contain only finite numbers")
    norm = math.sqrt(sum(value * value for value in vector))
    if not math.isclose(norm, 1.0, rel_tol=1e-3, abs_tol=1e-3):
        raise ValueError("Embedding vectors must be L2-normalized")


def cosine_similarity(left: list[float], right: list[float]) -> float:
    if len(left) != len(right):
        raise ValueError("Vectors must have equal dimensions")
    numerator = sum(first * second for first, second in zip(left, right, strict=True))
    left_norm = math.sqrt(sum(value * value for value in left))
    right_norm = math.sqrt(sum(value * value for value in right))
    if not left_norm or not right_norm:
        return 0.0
    return max(-1.0, min(1.0, numerator / (left_norm * right_norm)))


def _persisted_faiss_index(
    model_name: str,
    dimension: int,
    record_ids: list[int],
    vectors: list[list[float]],
) -> tuple[object, object, object] | None:
    try:
        faiss = importlib.import_module("faiss")
        numpy = importlib.import_module("numpy")
    except ImportError:
        return None

    settings = get_settings()
    directory = settings.VECTOR_INDEX_DIRECTORY.resolve()
    model_key = hashlib.sha256(model_name.encode("utf-8")).hexdigest()[:16]
    index_path = directory / f"pqi-{model_key}.faiss"
    metadata_path = directory / f"pqi-{model_key}.json"
    index: object | None = None

    try:
        metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
        if (
            isinstance(metadata, dict)
            and metadata.get("model_name") == model_name
            and metadata.get("dimension") == dimension
            and metadata.get("record_ids") == record_ids
        ):
            loaded_index = faiss.read_index(str(index_path))
            if loaded_index.d == dimension and loaded_index.ntotal == len(record_ids):
                index = loaded_index
    except (OSError, json.JSONDecodeError, RuntimeError, TypeError):
        pass

    if index is None:
        directory.mkdir(parents=True, exist_ok=True)
        index = faiss.IndexFlatIP(dimension)
        if vectors:
            matrix = numpy.asarray(vectors, dtype="float32")
            index.add(matrix)

        temporary_index = directory / f".{index_path.name}.{uuid4().hex}.tmp"
        temporary_metadata = directory / f".{metadata_path.name}.{uuid4().hex}.tmp"
        try:
            faiss.write_index(index, str(temporary_index))
            temporary_metadata.write_text(
                json.dumps(
                    {
                        "model_name": model_name,
                        "dimension": dimension,
                        "record_ids": record_ids,
                    },
                    separators=(",", ":"),
                ),
                encoding="utf-8",
            )
            os.replace(temporary_index, index_path)
            os.replace(temporary_metadata, metadata_path)
        finally:
            temporary_index.unlink(missing_ok=True)
            temporary_metadata.unlink(missing_ok=True)

    return faiss, numpy, index


def search_similar_records(
    session: Session,
    source_record_id: int,
    top_k: int = 10,
) -> SimilaritySearchResponse:
    started_at = time.perf_counter()
    if not 1 <= top_k <= 100:
        raise ValueError("top_k must be between 1 and 100")
    settings = get_settings()
    query_embedding = session.scalar(
        select(RecordEmbedding).where(
            RecordEmbedding.source_record_id == source_record_id,
            RecordEmbedding.model_name == settings.EMBEDDING_MODEL,
        )
    )
    if query_embedding is None:
        raise LookupError("No embedding exists for the requested source record")

    indexed_records = session.execute(
        select(RecordEmbedding, SourceRecord)
        .join(SourceRecord, SourceRecord.id == RecordEmbedding.source_record_id)
        .where(
            RecordEmbedding.model_name == settings.EMBEDDING_MODEL,
            SourceRecord.is_duplicate.is_(False),
        )
        .order_by(SourceRecord.id)
    ).all()
    record_ids = [record.id for _, record in indexed_records]
    vectors = [embedding.vector_json for embedding, _ in indexed_records]
    persisted_index = _persisted_faiss_index(
        settings.EMBEDDING_MODEL,
        settings.EMBEDDING_DIMENSION,
        record_ids,
        vectors,
    )
    if persisted_index is not None:
        _, numpy, index = persisted_index
        search_count = min(top_k + int(source_record_id in record_ids), index.ntotal)
        if search_count:
            query = numpy.asarray([query_embedding.vector_json], dtype="float32")
            scores, indices = index.search(query, search_count)
            search_results = [
                (
                    record_ids[int(index_value)],
                    max(-1.0, min(1.0, float(score))),
                )
                for index_value, score in zip(indices[0], scores[0], strict=True)
                if index_value >= 0
            ]
        else:
            search_results = []
        retrieval_method = "faiss_persisted_flat_inner_product"
    else:
        retrieval_method = "exact_cosine_fallback"
        search_results = sorted(
            (
                (record_id, cosine_similarity(query_embedding.vector_json, vector))
                for record_id, vector in zip(record_ids, vectors, strict=True)
                if record_id != source_record_id
            ),
            key=lambda result: result[1],
            reverse=True,
        )[:top_k]

    records_by_id = {record.id: record for _, record in indexed_records}
    output = [
        SimilarRecord(
            source_record_id=record_id,
            external_record_id=records_by_id[record_id].external_record_id,
            record_type=records_by_id[record_id].record_type,
            description=records_by_id[record_id].original_description,
            similarity_score=score,
        )
        for record_id, score in search_results
        if record_id != source_record_id
        and score >= settings.SIMILARITY_THRESHOLD
    ]
    return SimilaritySearchResponse(
        query_record_id=source_record_id,
        model_name=settings.EMBEDDING_MODEL,
        retrieval_method=retrieval_method,
        elapsed_ms=(time.perf_counter() - started_at) * 1000,
        results=output,
    )

