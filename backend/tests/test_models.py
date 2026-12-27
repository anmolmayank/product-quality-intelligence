from collections.abc import Iterator
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
from sqlalchemy import Engine, inspect
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

import app.models  # noqa: F401 - registers mapped models
from app.db.base import Base
from app.db.session import create_db_engine
from app.models import IngestionJob, SourceFile, SourceRecord, UploadBatch


@pytest.fixture
def engine(tmp_path: Path) -> Iterator[Engine]:
    database_engine = create_db_engine(f"sqlite:///{tmp_path / 'models.db'}")
    Base.metadata.create_all(database_engine)
    yield database_engine
    database_engine.dispose()


def create_batch_file(session: Session) -> tuple[UploadBatch, SourceFile]:
    batch = UploadBatch(batch_reference="batch-001")
    source_file = SourceFile(
        upload_batch=batch,
        original_filename="defects.csv",
        stored_filename="stored-defects.csv",
        source_type="defect_report",
        total_records=2,
        valid_records=2,
        rejected_records=0,
    )
    session.add_all([batch, source_file])
    session.flush()
    return batch, source_file


def create_record(
    session: Session,
    source_file: SourceFile,
    row_number: int,
    description: str,
    *,
    duplicate_of_id: int | None = None,
    is_duplicate: bool = False,
) -> SourceRecord:
    record = SourceRecord(
        source_file=source_file,
        row_number=row_number,
        record_type="defect_report",
        original_description=description,
        content_fingerprint="a" * 64,
        duplicate_of_id=duplicate_of_id,
        is_duplicate=is_duplicate,
    )
    session.add(record)
    session.flush()
    return record


def test_tables_are_created_and_models_are_registered(engine: Engine) -> None:
    table_names = set(inspect(engine).get_table_names())

    assert {
        "upload_batches",
        "source_files",
        "ingestion_jobs",
        "source_records",
    }.issubset(table_names)
    assert set(Base.metadata.tables).issuperset(table_names)


def test_relationships_and_utc_timestamps(engine: Engine) -> None:
    with Session(engine) as session:
        batch, source_file = create_batch_file(session)
        job = IngestionJob(source_file=source_file, attempt_number=1)
        session.add(job)
        record = create_record(session, source_file, 1, "Seal is leaking")

        assert batch.created_at.tzinfo is not None
        assert source_file.uploaded_at.tzinfo is not None
        assert job.created_at.tzinfo is not None
        assert record.created_at.tzinfo is not None
        session.commit()

        assert batch.source_files == [source_file]
        assert source_file.upload_batch is batch
        assert source_file.ingestion_jobs == [job]
        assert source_file.source_records == [record]


def test_timestamps_round_trip_as_utc_aware_values(engine: Engine) -> None:
    non_utc_timestamp = datetime(
        2025,
        1,
        2,
        12,
        30,
        tzinfo=timezone(timedelta(hours=5, minutes=30)),
    )
    expected_utc = non_utc_timestamp.astimezone(timezone.utc)

    with Session(engine) as session:
        batch, source_file = create_batch_file(session)
        batch.created_at = non_utc_timestamp
        batch.completed_at = non_utc_timestamp
        source_file.uploaded_at = non_utc_timestamp

        job = IngestionJob(
            source_file=source_file,
            attempt_number=1,
            started_at=non_utc_timestamp,
            completed_at=non_utc_timestamp,
            created_at=non_utc_timestamp,
        )
        record = SourceRecord(
            source_file=source_file,
            row_number=1,
            record_type="defect_report",
            original_description="UTC round-trip test",
            content_fingerprint="e" * 64,
            created_at=non_utc_timestamp,
        )
        session.add_all([job, record])
        session.commit()

        for entity in (batch, source_file, job, record):
            session.refresh(entity)

        timestamps = (
            batch.created_at,
            batch.completed_at,
            source_file.uploaded_at,
            job.started_at,
            job.completed_at,
            job.created_at,
            record.created_at,
        )
        assert all(timestamp == expected_utc for timestamp in timestamps)
        assert all(timestamp.tzinfo == timezone.utc for timestamp in timestamps)


def test_multiple_attempts_and_unique_attempt_number(engine: Engine) -> None:
    with Session(engine) as session:
        _, source_file = create_batch_file(session)
        session.add_all(
            [
                IngestionJob(source_file=source_file, attempt_number=1),
                IngestionJob(source_file=source_file, attempt_number=2),
            ]
        )
        session.commit()

        assert [job.attempt_number for job in source_file.ingestion_jobs] == [1, 2]

        session.add(IngestionJob(source_file=source_file, attempt_number=2))
        with pytest.raises(IntegrityError):
            session.commit()


def test_duplicate_and_independent_record_relationships(engine: Engine) -> None:
    with Session(engine) as session:
        _, source_file = create_batch_file(session)
        original = create_record(session, source_file, 1, "Original defect")
        duplicate = create_record(
            session,
            source_file,
            2,
            "Repeated defect",
            duplicate_of_id=original.id,
            is_duplicate=True,
        )
        independent = create_record(session, source_file, 3, "Independent defect")
        session.commit()

        assert duplicate.duplicate_of is original
        assert original.duplicate_submissions == [duplicate]
        assert independent.is_duplicate is False
        assert independent.duplicate_of is None


def test_source_file_row_number_must_be_unique(engine: Engine) -> None:
    with Session(engine) as session:
        _, source_file = create_batch_file(session)
        create_record(session, source_file, 1, "First row")
        session.add(
            SourceRecord(
                source_file=source_file,
                row_number=1,
                record_type="defect_report",
                original_description="Conflicting row",
                content_fingerprint="f" * 64,
            )
        )
        with pytest.raises(IntegrityError):
            session.commit()


def test_original_record_with_duplicate_submissions_cannot_be_deleted(
    engine: Engine,
) -> None:
    with Session(engine) as session:
        _, source_file = create_batch_file(session)
        original = create_record(session, source_file, 1, "Original defect")
        duplicate = create_record(
            session,
            source_file,
            2,
            "Duplicate defect",
            duplicate_of_id=original.id,
            is_duplicate=True,
        )
        original_id = original.id
        duplicate_id = duplicate.id
        session.commit()

        session.delete(original)
        with pytest.raises(IntegrityError):
            session.flush()
        session.rollback()

        retained_duplicate = session.get(SourceRecord, duplicate_id)
        assert retained_duplicate is not None
        assert retained_duplicate.duplicate_of_id == original_id
        assert retained_duplicate.duplicate_of is not None


def test_deleting_evidence_is_restricted_by_foreign_keys(engine: Engine) -> None:
    with Session(engine) as session:
        batch, source_file = create_batch_file(session)
        session.add(IngestionJob(source_file=source_file, attempt_number=1))
        session.commit()
        batch_id = batch.id

        session.delete(source_file)
        with pytest.raises(IntegrityError):
            session.commit()

    with Session(engine) as session:
        batch = session.get(UploadBatch, batch_id)
        assert batch is not None
        session.delete(batch)
        with pytest.raises(IntegrityError):
            session.commit()


def test_invalid_foreign_duplicate_reference_is_restricted(engine: Engine) -> None:
    with Session(engine) as session:
        _, source_file = create_batch_file(session)
        session.add(
            SourceRecord(
                source_file=source_file,
                row_number=1,
                record_type="defect_report",
                original_description="Orphan duplicate",
                content_fingerprint="b" * 64,
                duplicate_of_id=999,
                is_duplicate=True,
            )
        )
        with pytest.raises(IntegrityError):
            session.commit()


def test_duplicate_flags_and_self_references_are_invalid(engine: Engine) -> None:
    with Session(engine) as session:
        _, source_file = create_batch_file(session)
        inconsistent = SourceRecord(
            source_file=source_file,
            row_number=1,
            record_type="defect_report",
            original_description="Inconsistent duplicate",
            content_fingerprint="d" * 64,
            is_duplicate=True,
            duplicate_of_id=None,
        )
        session.add(inconsistent)
        with pytest.raises(IntegrityError):
            session.commit()

    with Session(engine) as session:
        _, source_file = create_batch_file(session)
        record = create_record(session, source_file, 1, "Self duplicate")
        record.is_duplicate = True
        record.duplicate_of_id = record.id
        with pytest.raises(IntegrityError):
            session.commit()


@pytest.mark.parametrize(
    ("field_values", "integrity_message"),
    [
        (
            {
                "status": "unknown",
            },
            "upload_batches_status",
        ),
        (
            {
                "valid_records": 11,
                "rejected_records": 0,
                "total_records": 10,
            },
            "source_files",
        ),
        (
            {
                "attempt_number": 0,
            },
            "ingestion_jobs",
        ),
        (
            {
                "row_number": 0,
            },
            "source_records",
        ),
    ],
)
def test_invalid_database_constraints(
    engine: Engine,
    field_values: dict[str, int | str],
    integrity_message: str,
) -> None:
    with Session(engine) as session:
        if "status" in field_values:
            session.add(UploadBatch(batch_reference="invalid-status", status=str(field_values["status"])))
        elif "attempt_number" in field_values:
            _, source_file = create_batch_file(session)
            session.add(
                IngestionJob(
                    source_file=source_file,
                    attempt_number=int(field_values["attempt_number"]),
                )
            )
        elif "row_number" in field_values:
            _, source_file = create_batch_file(session)
            session.add(
                SourceRecord(
                    source_file=source_file,
                    row_number=int(field_values["row_number"]),
                    record_type="defect_report",
                    original_description="Invalid row",
                    content_fingerprint="c" * 64,
                )
            )
        else:
            session.add(
                UploadBatch(
                    batch_reference="invalid-counts",
                    source_files=[
                        SourceFile(
                            original_filename="invalid.csv",
                            stored_filename="invalid.csv",
                            source_type="defect_report",
                            total_records=int(field_values["total_records"]),
                            valid_records=int(field_values["valid_records"]),
                            rejected_records=int(field_values["rejected_records"]),
                        )
                    ],
                )
            )

        with pytest.raises(IntegrityError):
            session.commit()
