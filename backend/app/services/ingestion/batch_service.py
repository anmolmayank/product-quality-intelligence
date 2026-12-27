"""Batch ingestion orchestration and safe local upload storage."""

import hashlib
import json
import logging
import os
import re
import tempfile
import time
import unicodedata
from dataclasses import dataclass
from pathlib import Path
from typing import cast
from uuid import uuid4

from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.core.config import get_settings
from app.models import IngestionJob, SourceFile, SourceRecord, UploadBatch
from app.models.upload_batch import utc_now
from app.schemas.ingestion import (
    BatchFileSummary,
    BatchStatus,
    BatchUploadResponse,
    FileStatus,
    IndividualFileResult,
    IngestionBatchSummary,
    RowRejection,
    SourceType,
)
from app.services.ingestion.csv_validator import (
    CSVValidationResult,
    RejectedCSVRow,
    ValidatedCSVRow,
    validate_csv,
)

ALLOWED_CSV_MIME_TYPES = {
    "",
    "application/csv",
    "application/octet-stream",
    "application/vnd.ms-excel",
    "text/csv",
    "text/plain",
}
logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class UploadedCSV:
    """An uploaded CSV payload and its user-provided metadata."""

    original_filename: str
    source_type: SourceType
    content: bytes
    content_type: str = ""


def normalize_description(value: str) -> str:
    """Normalize text for deterministic comparison without changing source text."""
    normalized = unicodedata.normalize("NFKC", value)
    return re.sub(r"\s+", " ", normalized).strip().casefold()


def content_fingerprint(normalized_description: str) -> str:
    """Return a stable SHA-256 fingerprint for normalized description content."""
    return hashlib.sha256(normalized_description.encode("utf-8")).hexdigest()


def _store_upload(content: bytes) -> tuple[str, Path]:
    settings = get_settings()
    directory = settings.UPLOAD_DIRECTORY.resolve()
    directory.mkdir(parents=True, exist_ok=True)
    stored_filename = f"{uuid4().hex}.upload"
    destination = directory / stored_filename

    temporary_path: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="wb",
            dir=directory,
            prefix=".pqi-upload-",
            delete=False,
        ) as temporary_file:
            temporary_path = Path(temporary_file.name)
            temporary_file.write(content)
            temporary_file.flush()
            os.fsync(temporary_file.fileno())
        os.replace(temporary_path, destination)
    finally:
        if temporary_path is not None:
            temporary_path.unlink(missing_ok=True)

    return stored_filename, destination


def _failure_detail(
    rejected_rows: list[RejectedCSVRow],
    errors: list[str],
    headers: list[str],
) -> str | None:
    if not errors and not rejected_rows:
        return None

    return json.dumps(
        {
            "errors": errors,
            "headers": headers,
            "rejected_rows": [
                {
                    "row_number": row.row_number,
                    "reason": row.reason,
                    "raw_values": row.raw_values,
                }
                for row in rejected_rows
            ],
        },
        ensure_ascii=False,
    )


def _source_record_for_row(
    session: Session,
    source_file: SourceFile,
    row: ValidatedCSVRow,
    normalized_description: str,
) -> SourceRecord:
    description = row.values["description"]
    external_record_id = row.values["external_record_id"]
    lookup_id = external_record_id.strip().casefold()
    canonical: SourceRecord | None = None

    if lookup_id:
        canonical = session.scalar(
            select(SourceRecord)
            .where(
                SourceRecord.record_type == source_file.source_type,
                func.lower(SourceRecord.external_record_id) == lookup_id,
                SourceRecord.is_duplicate.is_(False),
            )
            .order_by(SourceRecord.id)
            .limit(1)
        )

    severity = row.values.get("severity", "unknown").strip().casefold()
    severity = severity.replace("-", "_").replace(" ", "_") or "unknown"
    if severity not in {
        "unknown",
        "low",
        "medium",
        "high",
        "critical",
        "safety_critical",
    }:
        raise ValueError("severity must be unknown, low, medium, high, or critical")

    def impact_score(column_name: str) -> int:
        value = row.values.get(column_name, "").strip()
        if not value:
            return 1
        try:
            score = int(value)
        except ValueError as error:
            raise ValueError(f"{column_name} must be an integer from 1 to 5") from error
        if not 1 <= score <= 5:
            raise ValueError(f"{column_name} must be an integer from 1 to 5")
        return score

    return SourceRecord(
        source_file=source_file,
        external_record_id=external_record_id.strip() or None,
        source_data=json.dumps(row.values, ensure_ascii=False),
        row_number=row.row_number,
        record_type=source_file.source_type,
        original_description=description,
        normalized_description=normalized_description,
        content_fingerprint=content_fingerprint(normalized_description),
        severity=severity,
        customer_impact=impact_score("customer_impact"),
        business_impact=impact_score("business_impact"),
        duplicate_of_id=canonical.id if canonical is not None else None,
        is_duplicate=canonical is not None,
    )


def _stored_validation_errors(job: IngestionJob | None) -> tuple[list[str], list[RowRejection]]:
    if job is None or not job.error_message:
        return [], []

    details = json.loads(job.error_message)
    errors = details["errors"]
    rejected_rows = [
        RowRejection(row_number=row["row_number"], reason=row["reason"])
        for row in details["rejected_rows"]
    ]
    return errors, rejected_rows


def _file_response(source_file: SourceFile) -> IndividualFileResult:
    latest_job = max(
        source_file.ingestion_jobs,
        key=lambda job: job.attempt_number,
        default=None,
    )
    errors, rejected_rows = _stored_validation_errors(latest_job)
    return IndividualFileResult(
        source_file_id=source_file.id,
        original_filename=source_file.original_filename,
        source_type=cast(SourceType, source_file.source_type),
        status=cast(FileStatus, source_file.status),
        total_records=source_file.total_records,
        valid_records=source_file.valid_records,
        rejected_records=source_file.rejected_records,
        errors=errors,
        rejected_rows=rejected_rows,
    )


def _process_file_attempt(
    session: Session,
    source_file: SourceFile,
    content: bytes,
    attempt_number: int,
) -> None:
    validation_started = time.perf_counter()
    if len(content) > get_settings().MAX_UPLOAD_FILE_BYTES:
        validation = CSVValidationResult(
            filename=source_file.original_filename,
            errors=["File exceeds the configured per-file size limit"],
        )
    else:
        validation = validate_csv(source_file.original_filename, content)
    errors = list(validation.errors)
    mime_type = source_file.content_type.lower().split(";", maxsplit=1)[0].strip()
    if mime_type not in ALLOWED_CSV_MIME_TYPES:
        errors.append(f"Unsupported MIME type: {source_file.content_type or 'unknown'}")
    validation_ms = (time.perf_counter() - validation_started) * 1000

    rejected_rows = list(validation.rejected_rows)
    accepted_rows = list(validation.valid_rows)
    fatal_errors = [
        error for error in errors if not error.startswith("Malformed CSV row:")
    ]
    if fatal_errors and accepted_rows:
        rejected_rows.extend(
            RejectedCSVRow(
                row_number=row.row_number,
                reason=fatal_errors[-1],
                raw_values=list(row.values.values()),
            )
            for row in accepted_rows
        )
        accepted_rows = []

    processing_started = time.perf_counter()
    existing_rows = set(
        session.scalars(
            select(SourceRecord.row_number).where(
                SourceRecord.source_file_id == source_file.id
            )
        ).all()
    )
    process_rejections = rejected_rows
    processed_count = 0
    normalization_ms = 0.0
    if not fatal_errors:
        for row in accepted_rows:
            if row.row_number in existing_rows:
                processed_count += 1
                continue
            try:
                normalization_started = time.perf_counter()
                normalized = normalize_description(row.values["description"])
                normalization_ms += (time.perf_counter() - normalization_started) * 1000
                record = _source_record_for_row(
                    session,
                    source_file,
                    row,
                    normalized,
                )
            except ValueError as error:
                process_rejections.append(
                    RejectedCSVRow(
                        row_number=row.row_number,
                        reason=str(error),
                        raw_values=list(row.values.values()),
                    )
                )
                continue
            session.add(record)
            session.flush()
            processed_count += 1
    processing_ms = (time.perf_counter() - processing_started) * 1000

    total_records = processed_count + len(process_rejections)
    source_file.valid_records = processed_count
    source_file.rejected_records = len(process_rejections)
    source_file.total_records = total_records
    if errors and not processed_count:
        source_file.status = "validation_failed"
        job_status = "failed"
    elif processed_count and process_rejections:
        source_file.status = "completed"
        job_status = "partially_failed"
    elif processed_count:
        source_file.status = "completed"
        job_status = "completed"
    else:
        source_file.status = "validation_failed"
        job_status = "failed"

    headers = list(validation.valid_rows[0].values) if validation.valid_rows else []
    job = IngestionJob(
        source_file=source_file,
        attempt_number=attempt_number,
        status=job_status,
        processed_records=processed_count,
        failed_records=len(process_rejections),
        started_at=utc_now(),
        completed_at=utc_now(),
        error_message=_failure_detail(process_rejections, errors, headers),
    )
    session.add(job)
    logger.info(
        "ingestion_file_stages",
        extra={
            "file_validation_ms": round(validation_ms, 3),
            "normalization_ms": round(normalization_ms, 3),
            "record_processing_ms": round(processing_ms, 3),
            "valid_records": processed_count,
            "rejected_records": len(process_rejections),
        },
    )


def get_batch_response(
    session: Session,
    batch_reference: str,
) -> BatchUploadResponse | None:
    batch = session.scalar(
        select(UploadBatch)
        .options(
            selectinload(UploadBatch.source_files).selectinload(
                SourceFile.ingestion_jobs
            )
        )
        .where(UploadBatch.batch_reference == batch_reference)
    )
    if batch is None:
        return None

    files = [_file_response(source_file) for source_file in batch.source_files]
    successful_files = sum(
        file.status in {"validated", "completed"} for file in files
    )
    failed_files = sum(
        file.status in {"validation_failed", "failed"} for file in files
    )
    return BatchUploadResponse(
        batch_reference=batch.batch_reference,
        status=cast(BatchStatus, batch.status),
        total_files=len(files),
        successful_files=successful_files,
        failed_files=failed_files,
        files=files,
    )


def list_upload_batches(
    session: Session,
    *,
    offset: int,
    limit: int,
) -> tuple[int, list[IngestionBatchSummary]]:
    total = session.scalar(select(func.count(UploadBatch.id))) or 0
    batches = session.scalars(
        select(UploadBatch)
        .order_by(UploadBatch.created_at.desc(), UploadBatch.id.desc())
        .offset(offset)
        .limit(limit)
    ).all()
    if not batches:
        return total, []

    batch_ids = [batch.id for batch in batches]
    source_file_rows = session.execute(
        select(
            SourceFile.batch_id,
            SourceFile.id,
            SourceFile.original_filename,
            SourceFile.source_type,
            SourceFile.status,
            SourceFile.total_records,
            SourceFile.valid_records,
            SourceFile.rejected_records,
        )
        .where(SourceFile.batch_id.in_(batch_ids))
        .order_by(SourceFile.batch_id, SourceFile.id)
    ).all()
    files_by_batch: dict[int, list[BatchFileSummary]] = {
        batch_id: [] for batch_id in batch_ids
    }
    for (
        batch_id,
        source_file_id,
        original_filename,
        source_type,
        file_status,
        total_records,
        valid_records,
        rejected_records,
    ) in source_file_rows:
        files_by_batch[batch_id].append(
            BatchFileSummary(
                source_file_id=source_file_id,
                original_filename=original_filename,
                source_type=cast(SourceType, source_type),
                status=cast(FileStatus, file_status),
                total_records=total_records,
                valid_records=valid_records,
                rejected_records=rejected_records,
            )
        )

    items = []
    for batch in batches:
        files = files_by_batch[batch.id]
        items.append(
            IngestionBatchSummary(
                batch_reference=batch.batch_reference,
                status=cast(BatchStatus, batch.status),
                created_at=batch.created_at,
                completed_at=batch.completed_at,
                total_files=len(files),
                successful_files=sum(
                    file.status in {"validated", "completed"} for file in files
                ),
                failed_files=sum(
                    file.status in {"validation_failed", "failed"} for file in files
                ),
                files=files,
            )
        )
    return total, items


def process_upload_batch(
    session: Session,
    uploads: list[UploadedCSV],
) -> BatchUploadResponse:
    settings = get_settings()
    if not uploads:
        raise ValueError("At least one CSV file is required")
    if len(uploads) > settings.MAX_UPLOAD_FILES:
        raise ValueError(
            f"A batch may contain at most {settings.MAX_UPLOAD_FILES} files"
        )
    if sum(len(upload.content) for upload in uploads) > settings.MAX_UPLOAD_BATCH_BYTES:
        raise ValueError("The upload batch exceeds the configured size limit")

    batch = UploadBatch(batch_reference=str(uuid4()), status="processing")
    session.add(batch)
    session.commit()

    for upload in uploads:
        stored_filename, stored_path = _store_upload(upload.content)
        persisted = False

        try:
            with session.begin():
                source_file = SourceFile(
                    upload_batch=batch,
                    original_filename=upload.original_filename,
                    content_type=upload.content_type or "application/octet-stream",
                    stored_filename=stored_filename,
                    source_type=upload.source_type,
                    status="uploaded",
                    total_records=0,
                    valid_records=0,
                    rejected_records=0,
                )
                session.add(source_file)
                session.flush()
                _process_file_attempt(session, source_file, upload.content, 1)
            persisted = True
        finally:
            if not persisted:
                stored_path.unlink(missing_ok=True)

    session.refresh(batch)
    batch.source_files
    statuses = [source_file.status for source_file in batch.source_files]
    if all(status == "validation_failed" or status == "failed" for status in statuses):
        batch.status = "failed"
    elif any(status in {"validation_failed", "failed"} for status in statuses):
        batch.status = "partially_failed"
    else:
        batch.status = "completed"
    batch.completed_at = utc_now()
    session.commit()

    response = get_batch_response(session, batch.batch_reference)
    if response is None:
        raise RuntimeError("The persisted upload batch could not be retrieved")
    return response


def retry_source_file(
    session: Session,
    source_file_id: int,
) -> BatchUploadResponse | None:
    source_file = session.scalar(
        select(SourceFile)
        .options(
            selectinload(SourceFile.ingestion_jobs),
            selectinload(SourceFile.upload_batch),
        )
        .where(SourceFile.id == source_file_id)
    )
    if source_file is None:
        return None
    if source_file.status not in {"failed", "validation_failed"} and not source_file.rejected_records:
        raise ValueError("Only failed or partially failed files can be retried")

    upload_directory = get_settings().UPLOAD_DIRECTORY.resolve()
    stored_path = (upload_directory / source_file.stored_filename).resolve()
    if stored_path.parent != upload_directory:
        raise RuntimeError("Stored upload path escaped the configured upload directory")
    if not stored_path.is_file():
        raise FileNotFoundError("The stored upload is unavailable for retry")
    content = stored_path.read_bytes()
    attempt_number = max(
        (job.attempt_number for job in source_file.ingestion_jobs),
        default=0,
    ) + 1
    session.commit()

    with session.begin():
        _process_file_attempt(session, source_file, content, attempt_number)
        batch = source_file.upload_batch
        file_statuses = session.scalars(
            select(SourceFile.status).where(SourceFile.batch_id == batch.id)
        ).all()
        if all(status in {"validation_failed", "failed"} for status in file_statuses):
            batch.status = "failed"
        elif any(status in {"validation_failed", "failed"} for status in file_statuses):
            batch.status = "partially_failed"
        else:
            batch.status = "completed"
        batch.completed_at = utc_now()

    response = get_batch_response(session, source_file.upload_batch.batch_reference)
    if response is None:
        raise RuntimeError("The upload batch for the retried file could not be retrieved")
    return response
