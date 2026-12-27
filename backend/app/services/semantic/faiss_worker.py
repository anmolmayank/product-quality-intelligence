"""Run native FAISS operations outside the Torch-loaded application process."""

import hashlib
import json
import os
import sys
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
        return self


def _index_paths(directory: Path, model_name: str) -> tuple[Path, Path]:
    model_key = hashlib.sha256(model_name.encode("utf-8")).hexdigest()[:16]
    return (
        directory / f"pqi-{model_key}.faiss",
        directory / f"pqi-{model_key}.json",
    )


def _load_or_build_index(
    *,
    directory: Path,
    model_name: str,
    dimension: int,
    record_ids: list[int],
    vectors: list[list[float]],
) -> object:
    directory.mkdir(parents=True, exist_ok=True)
    index_path, metadata_path = _index_paths(directory, model_name)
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

    return index


def run_worker(request: FaissSearchRequest) -> dict[str, list[dict[str, int | float]]]:
    directory = request.index_directory.resolve()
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
