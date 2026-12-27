"""Quality-risk assessment and listing endpoints."""

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.schemas.quality import RiskAssessmentList, RiskAssessmentResponse
from app.services.risk import assess_risk, list_risk_assessments

router = APIRouter(prefix="/risks", tags=["risks"])


@router.post(
    "/records/{source_record_id}/assess",
    response_model=RiskAssessmentResponse,
    status_code=status.HTTP_201_CREATED,
)
def assess_record(
    source_record_id: int,
    session: Session = Depends(get_db),
) -> RiskAssessmentResponse:
    try:
        return assess_risk(session, source_record_id=source_record_id)
    except LookupError as error:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(error),
        ) from error
    except ValueError as error:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=str(error),
        ) from error


@router.post(
    "/clusters/{cluster_id}/assess",
    response_model=RiskAssessmentResponse,
    status_code=status.HTTP_201_CREATED,
)
def assess_cluster(
    cluster_id: int,
    session: Session = Depends(get_db),
) -> RiskAssessmentResponse:
    try:
        return assess_risk(session, cluster_id=cluster_id)
    except LookupError as error:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(error),
        ) from error
    except ValueError as error:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=str(error),
        ) from error


@router.get("", response_model=RiskAssessmentList)
def read_risk_assessments(
    category: str | None = Query(
        default=None,
        pattern="^(low|medium|high|critical)$",
    ),
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=50, ge=1, le=200),
    session: Session = Depends(get_db),
) -> RiskAssessmentList:
    total, assessments = list_risk_assessments(
        session,
        category=category,
        offset=offset,
        limit=limit,
    )
    return RiskAssessmentList(total=total, items=assessments)
