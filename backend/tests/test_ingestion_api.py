from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, select
from sqlalchemy.orm import Session

import app.models
from app.core.config import get_settings
from app.db.base import Base
from app.db.session import create_db_engine, get_db
from app.main import app
from app.models import IngestionJob, SourceFile, SourceRecord, UploadBatch


@pytest.fixture
def database_engine(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> Iterator[Engine]:
    engine = create_db_engine(f"sqlite:///{tmp_path / 'ingestion.db'}")
    Base.metadata.create_all(engine)
    monkeypatch.setenv("UPLOAD_DIRECTORY", str(tmp_path / "uploads"))
    get_settings.cache_clear()
    yield engine
    get_settings.cache_clear()
    engine.dispose()


@pytest.fixture
def client(database_engine: Engine) -> Iterator[TestClient]:
    def override_get_db() -> Iterator[Session]:
        with Session(database_engine) as session:
            yield session

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def test_upload_batch_preserves_valid_file_when_another_file_fails(
    client: TestClient,
    database_engine: Engine,
    tmp_path: Path,
) -> None:
    valid_csv = b"external_record_id,description\nD-1,  Seal leaks  \n"
    response = client.post(
        "/api/v1/ingestion/batches",
        files=[
            ("files", ("defects.csv", valid_csv, "text/csv")),
            ("source_type", (None, "defect_report")),
            ("files", ("notes.txt", b"not a CSV file", "text/plain")),
            ("source_type", (None, "support_ticket")),
        ],
    )

    assert response.status_code == 201
    body = response.json()
    assert body["status"] == "partially_failed"
    assert body["total_files"] == 2
    assert body["successful_files"] == 1
    assert body["failed_files"] == 1
    assert [file["status"] for file in body["files"]] == [
        "completed",
        "validation_failed",
    ]
    source_file_ids = [file["source_file_id"] for file in body["files"]]
    assert all(source_file_id > 0 for source_file_id in source_file_ids)

    batch_reference = body["batch_reference"]
    status_response = client.get(
        f"/api/v1/ingestion/batches/{batch_reference}"
    )
    assert status_response.status_code == 200
    assert status_response.json() == body
    assert [
        file["source_file_id"] for file in status_response.json()["files"]
    ] == source_file_ids

    with Session(database_engine) as session:
        batch = session.scalar(
            select(UploadBatch).where(
                UploadBatch.batch_reference == batch_reference
            )
        )
        assert batch is not None
        for file_result in body["files"]:
            source_file = session.get(SourceFile, file_result["source_file_id"])
            assert source_file is not None
            assert source_file.original_filename == file_result["original_filename"]
        record = session.scalar(select(SourceRecord))
        assert record is not None
        assert record.original_description == "  Seal leaks  "
        assert record.normalized_description == "seal leaks"
        assert record.source_data == (
            '{"external_record_id": "D-1", "description": "  Seal leaks  "}'
        )
        stored_files = list((tmp_path / "uploads").iterdir())
        assert len(stored_files) == 2
        assert valid_csv in [path.read_bytes() for path in stored_files]


def test_duplicate_ids_are_linked_but_same_text_with_other_ids_is_independent(
    client: TestClient,
    database_engine: Engine,
) -> None:
    content = (
        b"external_record_id,description\n"
        b"D-1,Same exact defect\n"
        b"D-1,Changed description for same source event\n"
        b"D-2,Same exact defect\n"
    )
    response = client.post(
        "/api/v1/ingestion/batches",
        files=[
            ("files", ("defects.csv", content, "text/csv")),
            ("source_type", (None, "defect_report")),
        ],
    )
    assert response.status_code == 201

    with Session(database_engine) as session:
        records = session.scalars(
            select(SourceRecord).order_by(SourceRecord.row_number)
        ).all()
        assert len(records) == 3
        assert records[0].is_duplicate is False
        assert records[1].is_duplicate is True
        assert records[1].duplicate_of_id == records[0].id
        assert records[2].is_duplicate is False
        assert records[2].duplicate_of_id is None


def test_rejected_row_values_and_reason_are_retained(
    client: TestClient,
    database_engine: Engine,
) -> None:
    content = (
        b"external_record_id,description\n"
        b"D-1,Valid description\n"
        b"D-2,\n"
    )
    response = client.post(
        "/api/v1/ingestion/batches",
        files=[
            ("files", ("defects.csv", content, "text/csv")),
            ("source_type", (None, "defect_report")),
        ],
    )

    assert response.status_code == 201
    result = response.json()["files"][0]
    assert result["total_records"] == 2
    assert result["valid_records"] == 1
    assert result["rejected_records"] == 1
    assert result["rejected_rows"] == [
        {"row_number": 3, "reason": "Missing required values: description"}
    ]
    file_id = result["source_file_id"]
    with Session(database_engine) as session:
        source_file = session.get(SourceFile, file_id)
        assert source_file is not None

    retry_response = client.post(
        f"/api/v1/ingestion/files/{file_id}/retry"
    )
    assert retry_response.status_code == 200
    retry_file = retry_response.json()["files"][0]
    assert retry_file["source_file_id"] == file_id
    with Session(database_engine) as session:
        jobs = session.scalars(
            select(IngestionJob)
            .where(IngestionJob.source_file_id == file_id)
            .order_by(IngestionJob.attempt_number)
        ).all()
        assert [job.attempt_number for job in jobs] == [1, 2]
        assert session.scalar(
            select(SourceRecord).where(SourceRecord.source_file_id == file_id)
        ) is not None


def test_upload_rejects_more_than_five_files(client: TestClient) -> None:
    parts = []
    for index in range(6):
        parts.extend(
            [
                ("files", (f"{index}.csv", b"external_record_id,description\n", "text/csv")),
                ("source_type", (None, "defect_report")),
            ]
        )

    response = client.post("/api/v1/ingestion/batches", files=parts)

    assert response.status_code == 422


def test_oversized_file_does_not_block_other_files(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("MAX_UPLOAD_FILE_BYTES", "40")
    get_settings.cache_clear()
    valid_csv = b"external_record_id,description\nD-1,leak\n"
    oversized_csv = (
        b"external_record_id,description\nD-2," + b"x" * 50 + b"\n"
    )

    response = client.post(
        "/api/v1/ingestion/batches",
        files=[
            ("files", ("valid.csv", valid_csv, "text/csv")),
            ("source_type", (None, "defect_report")),
            ("files", ("large.csv", oversized_csv, "text/csv")),
            ("source_type", (None, "support_ticket")),
        ],
    )

    assert response.status_code == 201
    body = response.json()
    assert body["status"] == "partially_failed"
    assert [file["status"] for file in body["files"]] == [
        "completed",
        "validation_failed",
    ]
