
from datetime import datetime, timezone

from sqlalchemy import CheckConstraint, DateTime, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


def utc_now() -> datetime:
    """Return the current UTC timestamp."""
    return datetime.now(timezone.utc)


class UploadBatch(Base):
    """Represents one user upload operation containing up to five files."""

    __tablename__ = "upload_batches"

    __table_args__ = (
        CheckConstraint(
            "status IN ('pending', 'processing', 'completed', 'partially_failed', 'failed')",
            name="ck_upload_batches_status",
        ),
        CheckConstraint(
            "length(batch_reference) > 0",
            name="ck_upload_batches_batch_reference",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)

    batch_reference: Mapped[str] = mapped_column(
        String(36),
        unique=True,
        nullable=False,
        index=True,
    )

    status: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
        default="pending",
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now,
    )

    completed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    source_files: Mapped[list["SourceFile"]] = relationship(
        back_populates="upload_batch",
        cascade="save-update, merge",
        passive_deletes=True,
    )
