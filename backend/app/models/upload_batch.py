
from datetime import datetime, timezone

from sqlalchemy import CheckConstraint, DateTime, String
from sqlalchemy.engine import Dialect
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.types import TypeDecorator

from app.db.base import Base


class UTCDateTime(TypeDecorator[datetime]):
    """Persist timestamps in UTC and restore UTC awareness when loaded."""

    impl = DateTime
    cache_ok = True

    def load_dialect_impl(self, dialect: Dialect) -> DateTime:
        return dialect.type_descriptor(DateTime(timezone=True))

    def process_bind_param(
        self,
        value: datetime | None,
        dialect: Dialect,
    ) -> datetime | None:
        if value is None:
            return None
        if value.tzinfo is None:
            return value.replace(tzinfo=timezone.utc)
        return value.astimezone(timezone.utc)

    def process_result_value(
        self,
        value: datetime | None,
        dialect: Dialect,
    ) -> datetime | None:
        if value is None:
            return None
        if value.tzinfo is None:
            return value.replace(tzinfo=timezone.utc)
        return value.astimezone(timezone.utc)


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
        UTCDateTime(),
        nullable=False,
        default=utc_now,
    )

    completed_at: Mapped[datetime | None] = mapped_column(
        UTCDateTime(),
        nullable=True,
    )

    source_files: Mapped[list["SourceFile"]] = relationship(
        back_populates="upload_batch",
        cascade="save-update, merge",
        passive_deletes=True,
    )
