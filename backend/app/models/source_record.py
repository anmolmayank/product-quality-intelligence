
from datetime import datetime

from sqlalchemy import (
    CheckConstraint,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.models.upload_batch import UTCDateTime, utc_now


class SourceRecord(Base):
    """Stores an individual quality record from an imported source file."""

    __tablename__ = "source_records"

    __table_args__ = (
        CheckConstraint(
            "record_type IN ('defect_report', 'warranty_claim', 'support_ticket')",
            name="ck_source_records_record_type",
        ),
        CheckConstraint(
            "row_number >= 1",
            name="ck_source_records_row_number",
        ),
        CheckConstraint(
            "severity IN ('unknown', 'low', 'medium', 'high', 'critical', "
            "'safety_critical')",
            name="ck_source_records_severity",
        ),
        CheckConstraint(
            "customer_impact >= 1 AND customer_impact <= 5 "
            "AND business_impact >= 1 AND business_impact <= 5",
            name="ck_source_records_impact_ranges",
        ),
        CheckConstraint(
            "length(original_description) > 0 "
            "AND length(content_fingerprint) = 64",
            name="ck_source_records_evidence",
        ),
        CheckConstraint(
            "is_duplicate IN (0, 1)",
            name="ck_source_records_is_duplicate",
        ),
        CheckConstraint(
            "(is_duplicate = 0 AND duplicate_of_id IS NULL) "
            "OR (is_duplicate = 1 AND duplicate_of_id IS NOT NULL)",
            name="ck_source_records_duplicate_consistency",
        ),
        CheckConstraint(
            "duplicate_of_id IS NULL OR duplicate_of_id != id",
            name="ck_source_records_not_self_duplicate",
        ),
        UniqueConstraint(
            "source_file_id",
            "row_number",
            name="uq_source_records_file_row",
        ),
        Index(
            "ix_source_records_content_fingerprint",
            "content_fingerprint",
        ),
        Index(
            "ix_source_records_external_id",
            "external_record_id",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)

    source_file_id: Mapped[int] = mapped_column(
        ForeignKey("source_files.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )

    external_record_id: Mapped[str | None] = mapped_column(
        String(255),
        nullable=True,
    )

    source_data: Mapped[str] = mapped_column(
        Text,
        nullable=False,
        default="{}",
        server_default="{}",
    )

    row_number: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    record_type: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
    )

    original_description: Mapped[str] = mapped_column(
        Text,
        nullable=False,
    )

    normalized_description: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    severity: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="unknown",
        server_default="unknown",
    )

    customer_impact: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=1,
        server_default="1",
    )

    business_impact: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=1,
        server_default="1",
    )

    content_fingerprint: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
    )

    duplicate_of_id: Mapped[int | None] = mapped_column(
        ForeignKey("source_records.id", ondelete="RESTRICT"),
        nullable=True,
    )

    is_duplicate: Mapped[bool] = mapped_column(
        default=False,
        nullable=False,
    )

    created_at: Mapped[datetime] = mapped_column(
        UTCDateTime(),
        nullable=False,
        default=utc_now,
    )

    source_file: Mapped["SourceFile"] = relationship(
        back_populates="source_records",
        passive_deletes=True,
    )

    duplicate_of: Mapped["SourceRecord | None"] = relationship(
        remote_side="SourceRecord.id",
        foreign_keys=[duplicate_of_id],
        back_populates="duplicate_submissions",
        passive_deletes=True,
    )

    duplicate_submissions: Mapped[list["SourceRecord"]] = relationship(
        foreign_keys=[duplicate_of_id],
        back_populates="duplicate_of",
        passive_deletes="all",
    )

    embeddings: Mapped[list["RecordEmbedding"]] = relationship(
        back_populates="source_record",
        cascade="save-update, merge",
        passive_deletes=True,
    )

    cluster_memberships: Mapped[list["ClusterMembership"]] = relationship(
        back_populates="source_record",
        cascade="save-update, merge",
        passive_deletes=True,
    )
