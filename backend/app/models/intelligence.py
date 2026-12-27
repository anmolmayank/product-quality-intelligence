"""Persistence models for semantic analysis, risk, RCA, and CAPA."""

from datetime import date, datetime
from typing import Any

from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    Date,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.models.upload_batch import UTCDateTime, utc_now


class RecordEmbedding(Base):
    """Rebuildable local embedding for one original source record."""

    __tablename__ = "record_embeddings"
    __table_args__ = (
        CheckConstraint("dimension > 0", name="ck_record_embeddings_dimension"),
        CheckConstraint(
            "length(vector_json) > 2",
            name="ck_record_embeddings_vector",
        ),
        UniqueConstraint(
            "source_record_id",
            "model_name",
            name="uq_record_embeddings_record_model",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    source_record_id: Mapped[int] = mapped_column(
        ForeignKey("source_records.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    model_name: Mapped[str] = mapped_column(String(255), nullable=False)
    dimension: Mapped[int] = mapped_column(Integer, nullable=False)
    vector_json: Mapped[list[float]] = mapped_column(JSON, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        UTCDateTime(),
        nullable=False,
        default=utc_now,
    )

    source_record: Mapped["SourceRecord"] = relationship(
        back_populates="embeddings",
        passive_deletes=True,
    )


class DefectCluster(Base):
    """A versioned DBSCAN group or an archived prior grouping."""

    __tablename__ = "defect_clusters"
    __table_args__ = (
        CheckConstraint(
            "status IN ('active', 'archived')",
            name="ck_defect_clusters_status",
        ),
        CheckConstraint("member_count >= 0", name="ck_defect_clusters_member_count"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    label: Mapped[str] = mapped_column(String(255), nullable=False)
    summary: Mapped[str] = mapped_column(Text, nullable=False)
    algorithm: Mapped[str] = mapped_column(String(50), nullable=False, default="dbscan")
    algorithm_parameters: Mapped[dict[str, Any]] = mapped_column(
        JSON,
        nullable=False,
        default=dict,
    )
    member_count: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="active",
    )
    created_at: Mapped[datetime] = mapped_column(
        UTCDateTime(),
        nullable=False,
        default=utc_now,
    )
    updated_at: Mapped[datetime] = mapped_column(
        UTCDateTime(),
        nullable=False,
        default=utc_now,
        onupdate=utc_now,
    )

    memberships: Mapped[list["ClusterMembership"]] = relationship(
        back_populates="cluster",
        cascade="save-update, merge",
        passive_deletes=True,
    )


class ClusterMembership(Base):
    """Traceable membership; density confidence is not a similarity score."""

    __tablename__ = "cluster_memberships"
    __table_args__ = (
        UniqueConstraint(
            "cluster_id",
            "source_record_id",
            name="uq_cluster_memberships_cluster_record",
        ),
        CheckConstraint(
            "cluster_confidence >= 0 AND cluster_confidence <= 1",
            name="ck_cluster_memberships_confidence",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    cluster_id: Mapped[int] = mapped_column(
        ForeignKey("defect_clusters.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    source_record_id: Mapped[int] = mapped_column(
        ForeignKey("source_records.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    cluster_confidence: Mapped[float] = mapped_column(Float, nullable=False)
    assigned_at: Mapped[datetime] = mapped_column(
        UTCDateTime(),
        nullable=False,
        default=utc_now,
    )

    cluster: Mapped["DefectCluster"] = relationship(back_populates="memberships")
    source_record: Mapped["SourceRecord"] = relationship(
        back_populates="cluster_memberships",
        passive_deletes=True,
    )


class RiskAssessment(Base):
    """Deterministic, explainable risk score for a cluster or single record."""

    __tablename__ = "risk_assessments"
    __table_args__ = (
        CheckConstraint(
            "(cluster_id IS NULL) != (source_record_id IS NULL)",
            name="ck_risk_assessments_single_target",
        ),
        CheckConstraint(
            "risk_score >= 0 AND risk_score <= 100",
            name="ck_risk_assessments_score",
        ),
        CheckConstraint("frequency >= 0", name="ck_risk_assessments_frequency"),
        CheckConstraint(
            "severity_score >= 1 AND severity_score <= 5 "
            "AND customer_impact_score >= 1 AND customer_impact_score <= 5 "
            "AND business_impact_score >= 1 AND business_impact_score <= 5",
            name="ck_risk_assessments_factor_ranges",
        ),
        CheckConstraint(
            "risk_category IN ('low', 'medium', 'high', 'critical')",
            name="ck_risk_assessments_category",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    cluster_id: Mapped[int | None] = mapped_column(
        ForeignKey("defect_clusters.id", ondelete="RESTRICT"),
        nullable=True,
        index=True,
    )
    source_record_id: Mapped[int | None] = mapped_column(
        ForeignKey("source_records.id", ondelete="RESTRICT"),
        nullable=True,
        index=True,
    )
    risk_score: Mapped[float] = mapped_column(Float, nullable=False)
    risk_category: Mapped[str] = mapped_column(String(20), nullable=False)
    frequency: Mapped[int] = mapped_column(Integer, nullable=False)
    severity_score: Mapped[int] = mapped_column(Integer, nullable=False)
    customer_impact_score: Mapped[int] = mapped_column(Integer, nullable=False)
    business_impact_score: Mapped[int] = mapped_column(Integer, nullable=False)
    safety_escalation: Mapped[bool] = mapped_column(Boolean, nullable=False)
    rule_version: Mapped[str] = mapped_column(String(50), nullable=False)
    explanation: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        UTCDateTime(),
        nullable=False,
        default=utc_now,
    )

    cluster: Mapped["DefectCluster | None"] = relationship()
    source_record: Mapped["SourceRecord | None"] = relationship()


class RootCauseAnalysis(Base):
    """Evidence-linked, reviewable local root-cause analysis."""

    __tablename__ = "root_cause_analyses"
    __table_args__ = (
        CheckConstraint(
            "(cluster_id IS NULL) != (source_record_id IS NULL)",
            name="ck_root_cause_analyses_single_target",
        ),
        CheckConstraint(
            "status IN ('running', 'insufficient_evidence', 'pending_review', "
            "'approved', 'rejected', 'failed')",
            name="ck_root_cause_analyses_status",
        ),
        CheckConstraint(
            "review_status IN ('pending', 'approved', 'rejected')",
            name="ck_root_cause_analyses_review_status",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    cluster_id: Mapped[int | None] = mapped_column(
        ForeignKey("defect_clusters.id", ondelete="RESTRICT"),
        nullable=True,
        index=True,
    )
    source_record_id: Mapped[int | None] = mapped_column(
        ForeignKey("source_records.id", ondelete="RESTRICT"),
        nullable=True,
        index=True,
    )
    problem_statement: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(30), nullable=False)
    review_status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="pending",
    )
    evidence_record_ids: Mapped[list[int]] = mapped_column(JSON, nullable=False)
    analysis_data: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    model_name: Mapped[str] = mapped_column(String(255), nullable=False)
    prompt_version: Mapped[str] = mapped_column(String(50), nullable=False)
    generated_at: Mapped[datetime] = mapped_column(
        UTCDateTime(),
        nullable=False,
        default=utc_now,
    )
    approved_at: Mapped[datetime | None] = mapped_column(
        UTCDateTime(),
        nullable=True,
    )

    steps: Mapped[list["FiveWhyStep"]] = relationship(
        back_populates="analysis",
        cascade="save-update, merge",
        passive_deletes=True,
        order_by="FiveWhyStep.path_number, FiveWhyStep.why_number",
    )
    actions: Mapped[list["CapaAction"]] = relationship(
        back_populates="analysis",
        cascade="save-update, merge",
        passive_deletes=True,
    )


class FiveWhyStep(Base):
    """One evidence-cited step in one causal path."""

    __tablename__ = "five_why_steps"
    __table_args__ = (
        UniqueConstraint(
            "analysis_id",
            "path_number",
            "why_number",
            name="uq_five_why_steps_path_why",
        ),
        CheckConstraint("path_number >= 1", name="ck_five_why_steps_path"),
        CheckConstraint(
            "why_number >= 1 AND why_number <= 5",
            name="ck_five_why_steps_why_number",
        ),
        CheckConstraint(
            "conclusion_type IN ('fact', 'inference', 'hypothesis')",
            name="ck_five_why_steps_conclusion_type",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    analysis_id: Mapped[int] = mapped_column(
        ForeignKey("root_cause_analyses.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    path_number: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    why_number: Mapped[int] = mapped_column(Integer, nullable=False)
    question: Mapped[str] = mapped_column(Text, nullable=False)
    answer: Mapped[str] = mapped_column(Text, nullable=False)
    conclusion_type: Mapped[str] = mapped_column(String(20), nullable=False)
    evidence_record_ids: Mapped[list[int]] = mapped_column(JSON, nullable=False)

    analysis: Mapped["RootCauseAnalysis"] = relationship(back_populates="steps")


class CapaAction(Base):
    """Corrective or preventive action with measurable outcome tracking."""

    __tablename__ = "capa_actions"
    __table_args__ = (
        CheckConstraint(
            "action_type IN ('corrective', 'preventive')",
            name="ck_capa_actions_type",
        ),
        CheckConstraint(
            "priority IN ('low', 'medium', 'high', 'critical')",
            name="ck_capa_actions_priority",
        ),
        CheckConstraint(
            "status IN ('planned', 'open', 'in_progress', 'implemented', "
            "'verified', 'ineffective', 'cancelled')",
            name="ck_capa_actions_status",
        ),
        CheckConstraint(
            "status != 'verified' OR "
            "(verification_evidence IS NOT NULL AND length(trim(verification_evidence)) > 0)",
            name="ck_capa_actions_verification_required",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    analysis_id: Mapped[int] = mapped_column(
        ForeignKey("root_cause_analyses.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    action_type: Mapped[str] = mapped_column(String(20), nullable=False)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    owner: Mapped[str] = mapped_column(String(255), nullable=False)
    priority: Mapped[str] = mapped_column(String(20), nullable=False)
    due_date: Mapped[date] = mapped_column(Date, nullable=False)
    success_criteria: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="planned",
    )
    verification_evidence: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        UTCDateTime(),
        nullable=False,
        default=utc_now,
    )
    updated_at: Mapped[datetime] = mapped_column(
        UTCDateTime(),
        nullable=False,
        default=utc_now,
        onupdate=utc_now,
    )

    analysis: Mapped["RootCauseAnalysis"] = relationship(back_populates="actions")
    history: Mapped[list["CapaActionHistory"]] = relationship(
        back_populates="action",
        cascade="save-update, merge",
        passive_deletes=True,
        order_by="CapaActionHistory.created_at",
    )


class CapaActionHistory(Base):
    """Append-only history for CAPA state and verification changes."""

    __tablename__ = "capa_action_history"

    id: Mapped[int] = mapped_column(primary_key=True)
    action_id: Mapped[int] = mapped_column(
        ForeignKey("capa_actions.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    previous_status: Mapped[str | None] = mapped_column(String(20), nullable=True)
    new_status: Mapped[str] = mapped_column(String(20), nullable=False)
    changed_by: Mapped[str] = mapped_column(String(255), nullable=False)
    note: Mapped[str | None] = mapped_column(Text, nullable=True)
    verification_evidence: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        UTCDateTime(),
        nullable=False,
        default=utc_now,
    )

    action: Mapped["CapaAction"] = relationship(back_populates="history")
