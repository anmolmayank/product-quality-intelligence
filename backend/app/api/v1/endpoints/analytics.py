"""Quality trend, risk, Pareto, and CAPA analytics endpoints."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.schemas.ingestion import SourceType
from app.schemas.quality import (
    AnalyticsSummaryResponse,
    CapaAnalyticsResponse,
    ParetoResponse,
    SeverityDistributionResponse,
    TrendResponse,
)
from app.services.analytics import (
    capa_metrics,
    pareto_metrics,
    record_trends,
    severity_distribution,
    summary_metrics,
)

router = APIRouter(prefix="/analytics", tags=["analytics"])


@router.get("/summary", response_model=AnalyticsSummaryResponse)
def read_summary(
    session: Session = Depends(get_db),
) -> AnalyticsSummaryResponse:
    return summary_metrics(session)


@router.get("/trends", response_model=list[TrendResponse])
def read_trends(
    days: int = Query(default=30, ge=1, le=365),
    source_type: SourceType | None = None,
    session: Session = Depends(get_db),
) -> list[TrendResponse]:
    try:
        return record_trends(session, days=days, source_type=source_type)
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error


@router.get("/pareto", response_model=ParetoResponse)
def read_pareto(
    limit: int = Query(default=20, ge=1, le=100),
    session: Session = Depends(get_db),
) -> ParetoResponse:
    try:
        return pareto_metrics(session, limit)
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error


@router.get("/severity", response_model=SeverityDistributionResponse)
def read_severity_distribution(
    session: Annotated[Session, Depends(get_db)],
) -> SeverityDistributionResponse:
    return severity_distribution(session)


@router.get("/capa", response_model=CapaAnalyticsResponse)
def read_capa_metrics(
    session: Session = Depends(get_db),
) -> CapaAnalyticsResponse:
    return capa_metrics(session)
