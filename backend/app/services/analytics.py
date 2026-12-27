"""Persisted-data analytics queries."""

from collections import Counter
from datetime import date, timedelta
from typing import cast

from sqlalchemy import and_, func, select
from sqlalchemy.orm import Session

from app.models import (
    CapaAction,
    ClusterMembership,
    DefectCluster,
    RiskAssessment,
    SourceRecord,
)
from app.schemas.quality import (
    AnalyticsSummaryResponse,
    CapaAnalyticsResponse,
    ParetoItem,
    ParetoResponse,
    RecordSeverity,
    SeverityDistributionResponse,
    TrendPoint,
    TrendResponse,
)


def summary_metrics(session: Session) -> AnalyticsSummaryResponse:
    total_records = session.scalar(select(func.count(SourceRecord.id))) or 0
    independent_records = session.scalar(
        select(func.count(SourceRecord.id)).where(SourceRecord.is_duplicate.is_(False))
    ) or 0
    duplicates = total_records - independent_records
    source_counts = dict(
        session.execute(
            select(SourceRecord.record_type, func.count(SourceRecord.id))
            .group_by(SourceRecord.record_type)
            .order_by(SourceRecord.record_type)
        ).all()
    )
    active_clusters = session.scalar(
        select(func.count(DefectCluster.id)).where(DefectCluster.status == "active")
    ) or 0

    latest_risk_counts: Counter[str] = Counter()
    seen_targets: set[tuple[str, int]] = set()
    assessments = session.scalars(
        select(RiskAssessment).order_by(
            RiskAssessment.created_at.desc(),
            RiskAssessment.id.desc(),
        )
    ).all()
    for assessment in assessments:
        target = (
            ("cluster", assessment.cluster_id)
            if assessment.cluster_id is not None
            else ("record", assessment.source_record_id)
        )
        if target in seen_targets:
            continue
        seen_targets.add(target)
        latest_risk_counts[assessment.risk_category] += 1

    capa_status_counts = dict(
        session.execute(
            select(CapaAction.status, func.count(CapaAction.id))
            .group_by(CapaAction.status)
            .order_by(CapaAction.status)
        ).all()
    )
    return AnalyticsSummaryResponse(
        total_records=total_records,
        independent_records=independent_records,
        duplicate_submissions=duplicates,
        records_by_source_type=source_counts,
        active_clusters=active_clusters,
        latest_risk_counts=dict(latest_risk_counts),
        capa_status_counts=capa_status_counts,
    )


def record_trends(
    session: Session,
    *,
    days: int,
    source_type: str | None,
) -> list[TrendResponse]:
    if not 1 <= days <= 365:
        raise ValueError("days must be between 1 and 365")
    start_date = date.today() - timedelta(days=days - 1)
    date_expression = func.date(SourceRecord.created_at)
    query = (
        select(SourceRecord.record_type, date_expression, func.count(SourceRecord.id))
        .where(
            SourceRecord.is_duplicate.is_(False),
            date_expression >= start_date.isoformat(),
        )
        .group_by(SourceRecord.record_type, date_expression)
        .order_by(SourceRecord.record_type, date_expression)
    )
    if source_type is not None:
        query = query.where(SourceRecord.record_type == source_type)

    points_by_source: dict[str, list[TrendPoint]] = {}
    for record_type, trend_date, count in session.execute(query):
        points_by_source.setdefault(record_type, []).append(
            TrendPoint(date=date.fromisoformat(trend_date), count=count)
        )
    if source_type is not None:
        points_by_source.setdefault(source_type, [])
    return [
        TrendResponse(source_type=record_type, points=points)
        for record_type, points in sorted(points_by_source.items())
    ]


def pareto_metrics(session: Session, limit: int) -> ParetoResponse:
    if not 1 <= limit <= 100:
        raise ValueError("limit must be between 1 and 100")
    total = session.scalar(
        select(func.count(SourceRecord.id)).where(
            SourceRecord.is_duplicate.is_(False)
        )
    ) or 0
    grouped = session.execute(
        select(
            SourceRecord.content_fingerprint,
            func.min(SourceRecord.original_description),
            func.count(SourceRecord.id),
        )
        .where(SourceRecord.is_duplicate.is_(False))
        .group_by(SourceRecord.content_fingerprint)
        .order_by(func.count(SourceRecord.id).desc(), SourceRecord.content_fingerprint)
        .limit(limit)
    ).all()

    record_ids_by_fingerprint: dict[str, set[int]] = {}
    cluster_ids_by_fingerprint: dict[str, set[int]] = {}
    fingerprints = [fingerprint for fingerprint, _, _ in grouped]
    if fingerprints:
        associations = session.execute(
            select(
                SourceRecord.content_fingerprint,
                SourceRecord.id,
                DefectCluster.id,
            )
            .outerjoin(
                ClusterMembership,
                ClusterMembership.source_record_id == SourceRecord.id,
            )
            .outerjoin(
                DefectCluster,
                and_(
                    DefectCluster.id == ClusterMembership.cluster_id,
                    DefectCluster.status == "active",
                ),
            )
            .where(
                SourceRecord.is_duplicate.is_(False),
                SourceRecord.content_fingerprint.in_(fingerprints),
            )
        ).all()
        for fingerprint, record_id, cluster_id in associations:
            record_ids_by_fingerprint.setdefault(fingerprint, set()).add(record_id)
            if cluster_id is not None:
                cluster_ids_by_fingerprint.setdefault(fingerprint, set()).add(
                    cluster_id
                )

    cumulative = 0
    items: list[ParetoItem] = []
    for fingerprint, description, frequency in grouped:
        cumulative += frequency
        items.append(
            ParetoItem(
                fingerprint=fingerprint,
                description=description,
                frequency=frequency,
                cumulative_percent=round(100 * cumulative / total, 2) if total else 0,
                source_record_ids=sorted(
                    record_ids_by_fingerprint.get(fingerprint, set())
                ),
                cluster_ids=sorted(
                    cluster_ids_by_fingerprint.get(fingerprint, set())
                ),
            )
        )
    return ParetoResponse(total_independent_records=total, items=items)


def severity_distribution(session: Session) -> SeverityDistributionResponse:
    severity_values: tuple[RecordSeverity, ...] = (
        "unknown",
        "low",
        "medium",
        "high",
        "critical",
        "safety_critical",
    )
    counts: dict[RecordSeverity, int] = dict.fromkeys(severity_values, 0)
    grouped = session.execute(
        select(SourceRecord.severity, func.count(SourceRecord.id))
        .where(SourceRecord.is_duplicate.is_(False))
        .group_by(SourceRecord.severity)
    )
    for severity, count in grouped:
        counts[cast(RecordSeverity, severity)] = count

    return SeverityDistributionResponse(
        total_independent_records=sum(counts.values()),
        counts=counts,
    )


def capa_metrics(session: Session) -> CapaAnalyticsResponse:
    status_counts = dict(
        session.execute(
            select(CapaAction.status, func.count(CapaAction.id))
            .group_by(CapaAction.status)
            .order_by(CapaAction.status)
        ).all()
    )
    action_type_counts = dict(
        session.execute(
            select(CapaAction.action_type, func.count(CapaAction.id))
            .group_by(CapaAction.action_type)
            .order_by(CapaAction.action_type)
        ).all()
    )
    total_actions = sum(status_counts.values())
    overdue_actions = session.scalar(
        select(func.count(CapaAction.id)).where(
            CapaAction.due_date < date.today(),
            CapaAction.status.not_in(("verified", "cancelled")),
        )
    ) or 0
    return CapaAnalyticsResponse(
        total_actions=total_actions,
        status_counts=status_counts,
        action_type_counts=action_type_counts,
        overdue_actions=overdue_actions,
    )
