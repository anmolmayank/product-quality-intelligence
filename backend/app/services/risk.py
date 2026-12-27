"""Deterministic and explainable quality-risk scoring."""

import re

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import (
    ClusterMembership,
    DefectCluster,
    RiskAssessment,
    SourceRecord,
)

RULE_VERSION = "pqi-risk-v1"
SEVERITY_SCORES = {
    "unknown": 1,
    "low": 1,
    "medium": 2,
    "high": 4,
    "critical": 5,
    "safety_critical": 5,
}
SAFETY_PATTERN = re.compile(
    r"\b(injury|injured|fire|electric shock|burn|toxic|fatal|safety hazard)\b",
    re.IGNORECASE,
)


def _category(score: float) -> str:
    if score >= 75:
        return "critical"
    if score >= 50:
        return "high"
    if score >= 25:
        return "medium"
    return "low"


def _records_for_risk(
    session: Session,
    *,
    cluster_id: int | None,
    source_record_id: int | None,
) -> list[SourceRecord]:
    if cluster_id is not None:
        cluster = session.get(DefectCluster, cluster_id)
        if cluster is None:
            raise LookupError(f"Unknown cluster ID: {cluster_id}")
        return session.scalars(
            select(SourceRecord)
            .join(
                ClusterMembership,
                ClusterMembership.source_record_id == SourceRecord.id,
            )
            .where(
                ClusterMembership.cluster_id == cluster_id,
                SourceRecord.is_duplicate.is_(False),
            )
            .order_by(SourceRecord.id)
        ).all()

    record = session.get(SourceRecord, source_record_id)
    if record is None:
        raise LookupError(f"Unknown source record ID: {source_record_id}")
    canonical = record.duplicate_of if record.is_duplicate else record
    if canonical is None:
        raise ValueError("Duplicate record has no canonical evidence record")
    return session.scalars(
        select(SourceRecord)
        .where(
            SourceRecord.content_fingerprint == canonical.content_fingerprint,
            SourceRecord.is_duplicate.is_(False),
        )
        .order_by(SourceRecord.id)
    ).all()


def assess_risk(
    session: Session,
    *,
    cluster_id: int | None = None,
    source_record_id: int | None = None,
) -> RiskAssessment:
    if (cluster_id is None) == (source_record_id is None):
        raise ValueError("Provide exactly one of cluster_id or source_record_id")

    records = _records_for_risk(
        session,
        cluster_id=cluster_id,
        source_record_id=source_record_id,
    )
    if not records:
        raise ValueError("No independent source records are available for scoring")

    frequency = len(records)
    severity_score = max(SEVERITY_SCORES.get(record.severity, 1) for record in records)
    customer_impact_score = max(record.customer_impact for record in records)
    business_impact_score = max(record.business_impact for record in records)
    safety_escalation = any(
        record.severity == "safety_critical"
        or SAFETY_PATTERN.search(record.original_description) is not None
        for record in records
    )
    frequency_factor = min(frequency, 10) / 10
    score = round(
        100
        * (
            0.30 * frequency_factor
            + 0.30 * severity_score / 5
            + 0.20 * customer_impact_score / 5
            + 0.20 * business_impact_score / 5
        ),
        2,
    )
    if safety_escalation:
        score = 100.0
    category = "critical" if safety_escalation else _category(score)
    explanation = (
        f"Rule {RULE_VERSION}: frequency={frequency} (30%), "
        f"severity={severity_score}/5 (30%), "
        f"customer impact={customer_impact_score}/5 (20%), "
        f"business impact={business_impact_score}/5 (20%). "
        f"Deterministic score={score:.2f}/100; category={category}."
    )
    if safety_escalation:
        explanation += " Safety-critical evidence triggers mandatory escalation."

    assessment = RiskAssessment(
        cluster_id=cluster_id,
        source_record_id=source_record_id,
        risk_score=score,
        risk_category=category,
        frequency=frequency,
        severity_score=severity_score,
        customer_impact_score=customer_impact_score,
        business_impact_score=business_impact_score,
        safety_escalation=safety_escalation,
        rule_version=RULE_VERSION,
        explanation=explanation,
    )
    session.add(assessment)
    session.commit()
    session.refresh(assessment)
    return assessment


def list_risk_assessments(
    session: Session,
    *,
    category: str | None,
    offset: int,
    limit: int,
) -> tuple[int, list[RiskAssessment]]:
    query = select(RiskAssessment)
    count_query = select(func.count(RiskAssessment.id))
    if category is not None:
        query = query.where(RiskAssessment.risk_category == category)
        count_query = count_query.where(RiskAssessment.risk_category == category)
    count = session.scalar(count_query) or 0
    rows = session.scalars(
        query.order_by(RiskAssessment.created_at.desc(), RiskAssessment.id.desc())
        .offset(offset)
        .limit(limit)
    ).all()
    return count, rows


def get_risk_assessment(
    session: Session,
    assessment_id: int,
) -> RiskAssessment | None:
    return session.get(RiskAssessment, assessment_id)
