"""Run native FAISS operations outside the Torch-loaded application process."""

import fcntl
import hashlib
import json
import math
import os
import sys
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from uuid import uuid4

import faiss
import numpy
from pydantic import BaseModel, Field, model_validator


class FaissSearchRequest(BaseModel):
    model_name: str
    dimension: int = Field(ge=1)
    record_ids: list[int]
    vectors: list[list[float]]
    query_vector: list[float]
    query_record_id: int = Field(ge=1)
    top_k: int = Field(ge=1, le=100)
    index_directory: Path

    @model_validator(mode="after")
    def validate_vector_dimensions(self) -> "FaissSearchRequest":
        if len(self.record_ids) != len(self.vectors):
            raise ValueError("Record IDs and embedding vectors must have equal lengths")
        if len(self.query_vector) != self.dimension:
            raise ValueError("Query vector dimension does not match the index")
        if any(len(vector) != self.dimension for vector in self.vectors):
            raise ValueError("Embedding vector dimension does not match the index")
        if any(
            not math.isfinite(value)
            for vector in [*self.vectors, self.query_vector]
            for value in vector
        ):
            raise ValueError("Embedding vectors must contain finite values")
        return self


def _model_key(model_name: str) -> str:
    return hashlib.sha256(model_name.encode("utf-8")).hexdigest()[:16]


def _manifest_path(directory: Path, model_name: str) -> Path:
    model_key = _model_key(model_name)
    return directory / f"pqi-{model_key}.json"


def _lock_path(directory: Path, model_name: str) -> Path:
    model_key = _model_key(model_name)
    return directory / f".pqi-{model_key}.lock"


def _index_path(
    directory: Path,
    model_name: str,
    vector_fingerprint: str,
) -> Path:
    model_key = _model_key(model_name)
    return directory / f"pqi-{model_key}-{vector_fingerprint}.faiss"


@contextmanager
def _index_lock(directory: Path, model_name: str) -> Iterator[None]:
    directory.mkdir(parents=True, exist_ok=True)
    with _lock_path(directory, model_name).open("a+b") as lock_file:
        fcntl.flock(lock_file.fileno(), fcntl.LOCK_EX)
        try:
            yield
        finally:
            fcntl.flock(lock_file.fileno(), fcntl.LOCK_UN)


def _vector_matrix(
    vectors: list[list[float]],
    record_count: int,
    dimension: int,
) -> numpy.ndarray:
    try:
        matrix = numpy.asarray(vectors, dtype="<f4").reshape((record_count, dimension))
    except (TypeError, ValueError) as error:
        raise ValueError("Embedding vectors do not match the index shape") from error
    matrix = numpy.ascontiguousarray(matrix, dtype="<f4")
    if not numpy.isfinite(matrix).all():
        raise ValueError("Embedding vectors must contain finite values")
    return matrix


def _vector_fingerprint(matrix: numpy.ndarray) -> str:
    canonical = numpy.ascontiguousarray(matrix, dtype="<f4")
    digest = hashlib.sha256()
    digest.update(int(canonical.shape[0]).to_bytes(8, "little"))
    digest.update(int(canonical.shape[1]).to_bytes(8, "little"))
    digest.update(canonical.tobytes(order="C"))
    return digest.hexdigest()


def _read_matching_index(
    index_path: Path,
    *,
    dimension: int,
    record_count: int,
    vector_fingerprint: str,
) -> object | None:
    try:
        index = faiss.read_index(str(index_path))
        if index.d != dimension or index.ntotal != record_count:
            return None
        if record_count:
            stored_matrix = index.reconstruct_n(0, record_count)
            if _vector_fingerprint(stored_matrix) != vector_fingerprint:
                return None
        return index
    except (OSError, RuntimeError, TypeError, ValueError):
        return None


def _write_manifest_atomically(manifest_path: Path, metadata: dict[str, object]) -> None:
    temporary_path = manifest_path.with_name(
        f".{manifest_path.name}.{uuid4().hex}.tmp"
    )
    try:
        with temporary_path.open("x", encoding="utf-8") as file:
            json.dump(metadata, file, separators=(",", ":"))
            file.flush()
            os.fsync(file.fileno())
        os.replace(temporary_path, manifest_path)
    finally:
        temporary_path.unlink(missing_ok=True)


def _write_index_atomically(index_path: Path, index: object) -> None:
    temporary_path = index_path.with_name(f".{index_path.name}.{uuid4().hex}.tmp")
    try:
        faiss.write_index(index, str(temporary_path))
        with temporary_path.open("r+b") as file:
            os.fsync(file.fileno())
        os.replace(temporary_path, index_path)
    finally:
        temporary_path.unlink(missing_ok=True)


def _expected_metadata(
    *,
    model_name: str,
    dimension: int,
    record_ids: list[int],
    vector_fingerprint: str,
    index_path: Path,
) -> dict[str, object]:
    return {
        "model_name": model_name,
        "dimension": dimension,
        "record_ids": record_ids,
        "vector_fingerprint": vector_fingerprint,
        "index_filename": index_path.name,
    }


def _load_or_build_index(
    *,
    directory: Path,
    model_name: str,
    dimension: int,
    record_ids: list[int],
    vectors: list[list[float]],
) -> object:
    matrix = _vector_matrix(vectors, len(record_ids), dimension)
    vector_fingerprint = _vector_fingerprint(matrix)
    manifest_path = _manifest_path(directory, model_name)
    index_path = _index_path(directory, model_name, vector_fingerprint)
    expected_metadata = _expected_metadata(
        model_name=model_name,
        dimension=dimension,
        record_ids=record_ids,
        vector_fingerprint=vector_fingerprint,
        index_path=index_path,
    )

    try:
        metadata = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        metadata = None

    index = _read_matching_index(
        index_path,
        dimension=dimension,
        record_count=len(record_ids),
        vector_fingerprint=vector_fingerprint,
    )
    if index is None:
        index = faiss.IndexFlatIP(dimension)
        if record_ids:
            index.add(matrix)
        _write_index_atomically(index_path, index)
    if metadata != expected_metadata:
        _write_manifest_atomically(manifest_path, expected_metadata)
    return index


def run_worker(request: FaissSearchRequest) -> dict[str, list[dict[str, int | float]]]:
    directory = request.index_directory.resolve()
    with _index_lock(directory, request.model_name):
        index = _load_or_build_index(
            directory=directory,
            model_name=request.model_name,
            dimension=request.dimension,
            record_ids=request.record_ids,
            vectors=request.vectors,
        )
        search_count = min(
            request.top_k + int(request.query_record_id in request.record_ids),
            index.ntotal,
        )
        if not search_count:
            return {"results": []}

        query = numpy.asarray([request.query_vector], dtype="float32")
        scores, indices = index.search(query, search_count)
        return {
            "results": [
                {
                    "record_id": request.record_ids[int(index_value)],
                    "score": max(-1.0, min(1.0, float(score))),
                }
                for index_value, score in zip(indices[0], scores[0], strict=True)
                if index_value >= 0
            ]
        }


def main() -> None:
    request = FaissSearchRequest.model_validate_json(sys.stdin.read())
    json.dump(run_worker(request), sys.stdout, separators=(",", ":"))


if __name__ == "__main__":
    main()
