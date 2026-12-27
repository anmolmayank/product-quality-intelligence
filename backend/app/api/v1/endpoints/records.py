"""Paginated source-record retrieval and filtering."""

import json

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models import ClusterMembership, SourceFile, SourceRecord
from app.schemas.ingestion import SourceType
from app.schemas.quality import SourceRecordPage, SourceRecordResponse

router = APIRouter(prefix="/records", tags=["records"])


def _record_response(
    record: SourceRecord,
    original_filename: str,
) -> SourceRecordResponse:
    source_data = json.loads(record.source_data)
    if not isinstance(source_data, dict) or not all(
        isinstance(key, str) and isinstance(value, str)
        for key, value in source_data.items()
    ):
        raise RuntimeError(f"Source record {record.id} has invalid retained source data")
    return SourceRecordResponse(
        id=record.id,
        source_file_id=record.source_file_id,
        original_filename=original_filename,
        external_record_id=record.external_record_id,
        source_data=source_data,
        row_number=record.row_number,
        record_type=record.record_type,
        original_description=record.original_description,
        normalized_description=record.normalized_description,
        severity=record.severity,
        customer_impact=record.customer_impact,
        business_impact=record.business_impact,
        content_fingerprint=record.content_fingerprint,
        duplicate_of_id=record.duplicate_of_id,
        is_duplicate=record.is_duplicate,
        created_at=record.created_at,
    )


@router.get("", response_model=SourceRecordPage)
def list_records(
    source_type: SourceType | None = None,
    search: str | None = Query(default=None, min_length=1, max_length=200),
    content_fingerprint: str | None = Query(
        default=None,
        pattern="^[0-9a-f]{64}$",
    ),
    cluster_id: int | None = Query(default=None, ge=1),
    include_duplicates: bool = False,
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=50, ge=1, le=200),
    session: Session = Depends(get_db),
) -> SourceRecordPage:
    query = (
        select(SourceRecord, SourceFile.original_filename)
        .join(SourceFile, SourceFile.id == SourceRecord.source_file_id)
    )
    count_query = select(func.count(SourceRecord.id)).join(
        SourceFile,
        SourceFile.id == SourceRecord.source_file_id,
    )
    conditions = []
    if source_type is not None:
        conditions.append(SourceRecord.record_type == source_type)
    if search is not None:
        escaped = search.replace("%", r"\%").replace("_", r"\_")
        conditions.append(
            SourceRecord.normalized_description.ilike(f"%{escaped}%", escape="\\")
        )
    if content_fingerprint is not None:
        conditions.append(SourceRecord.content_fingerprint == content_fingerprint)
    if not include_duplicates:
        conditions.append(SourceRecord.is_duplicate.is_(False))
    if cluster_id is not None:
        cluster_records = select(ClusterMembership.source_record_id).where(
            ClusterMembership.cluster_id == cluster_id
        )
        conditions.append(SourceRecord.id.in_(cluster_records))
    if conditions:
        query = query.where(*conditions)
        count_query = count_query.where(*conditions)

    total = session.scalar(count_query) or 0
    rows = session.execute(
        query.order_by(SourceRecord.created_at.desc(), SourceRecord.id.desc())
        .offset(offset)
        .limit(limit)
    ).all()
    return SourceRecordPage(
        total=total,
        offset=offset,
        limit=limit,
        items=[
            _record_response(record, original_filename)
            for record, original_filename in rows
        ],
    )


@router.get("/{source_record_id}", response_model=SourceRecordResponse)
def read_record(
    source_record_id: int,
    session: Session = Depends(get_db),
) -> SourceRecordResponse:
    row = session.execute(
        select(SourceRecord, SourceFile.original_filename)
        .join(SourceFile, SourceFile.id == SourceRecord.source_file_id)
        .where(SourceRecord.id == source_record_id)
    ).first()
    if row is None:
        raise HTTPException(status_code=404, detail="Source record not found")
    return _record_response(row[0], row[1])
