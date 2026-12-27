
from datetime import datetime

from sqlalchemy import (
    CheckConstraint,
    ForeignKey,
    Integer,
    String,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.models.upload_batch import UTCDateTime, utc_now


class SourceFile(Base):
    """Represents an individual file uploaded within an upload batch."""

    __tablename__ = "source_files"

    __table_args__ = (
        CheckConstraint(
            "source_type IN ('defect_report', 'warranty_claim', 'support_ticket')",
            name="ck_source_files_source_type",
        ),
        CheckConstraint(
            "status IN ('uploaded', 'validating', 'validated', "
            "'validation_failed', 'processing', 'completed', 'failed')",
            name="ck_source_files_status",
        ),
        CheckConstraint(
            "total_records >= 0 AND valid_records >= 0 "
            "AND rejected_records >= 0",
            name="ck_source_files_record_counts",
        ),
        CheckConstraint(
            "valid_records <= total_records "
            "AND rejected_records <= total_records "
            "AND valid_records + rejected_records <= total_records",
            name="ck_source_files_count_totals",
        ),
        CheckConstraint(
            "length(original_filename) > 0 AND length(stored_filename) > 0",
            name="ck_source_files_filenames",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)

    batch_id: Mapped[int] = mapped_column(
        ForeignKey("upload_batches.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )

    original_filename: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
    )

    content_type: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
        default="application/octet-stream",
        server_default="application/octet-stream",
    )

    stored_filename: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
        unique=True,
    )

    source_type: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
    )

    status: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
        default="uploaded",
    )

    total_records: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
    )

    valid_records: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
    )

    rejected_records: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
    )

    uploaded_at: Mapped[datetime] = mapped_column(
        UTCDateTime(),
        nullable=False,
        default=utc_now,
    )

    upload_batch: Mapped["UploadBatch"] = relationship(
        back_populates="source_files",
        passive_deletes=True,
    )

    ingestion_jobs: Mapped[list["IngestionJob"]] = relationship(
        back_populates="source_file",
        cascade="save-update, merge",
        passive_deletes=True,
    )

    source_records: Mapped[list["SourceRecord"]] = relationship(
        back_populates="source_file",
        cascade="save-update, merge",
        passive_deletes=True,
    )
