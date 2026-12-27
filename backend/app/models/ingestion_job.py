
from datetime import datetime

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.models.upload_batch import utc_now


class IngestionJob(Base):
    """Tracks an individual processing attempt for an uploaded source file."""

    __tablename__ = "ingestion_jobs"

    __table_args__ = (
        UniqueConstraint(
            "source_file_id",
            "attempt_number",
            name="uq_ingestion_jobs_file_attempt",
        ),
        CheckConstraint(
            "attempt_number >= 1",
            name="ck_ingestion_jobs_attempt_number",
        ),
        CheckConstraint(
            "status IN ('pending', 'running', 'completed', 'partially_failed', 'failed')",
            name="ck_ingestion_jobs_status",
        ),
        CheckConstraint(
            "processed_records >= 0 AND failed_records >= 0",
            name="ck_ingestion_jobs_record_counts",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)

    source_file_id: Mapped[int] = mapped_column(
        ForeignKey("source_files.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )

    attempt_number: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=1,
    )

    status: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
        default="pending",
    )

    processed_records: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
    )

    failed_records: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
    )

    started_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    completed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now,
    )

    error_message: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    source_file: Mapped["SourceFile"] = relationship(
        back_populates="ingestion_jobs",
        passive_deletes=True,
    )
