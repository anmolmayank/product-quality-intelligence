"""Evidence-based root-cause analysis and review endpoints."""

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.schemas.quality import (
    RootCauseAnalysisPage,
    RootCauseAnalysisResponse,
    RootCauseRequest,
    RootCauseReviewRequest,
)
from app.services.root_cause import (
    RootCauseServiceError,
    analyze_root_cause,
    get_root_cause_analysis,
    list_root_cause_analyses,
    review_root_cause_analysis,
)

router = APIRouter(prefix="/root-cause", tags=["root-cause"])


@router.get("/analyses", response_model=RootCauseAnalysisPage)
def read_analyses(
    analysis_status: str | None = Query(
        default=None,
        alias="status",
        pattern="^(running|insufficient_evidence|pending_review|approved|rejected|failed)$",
    ),
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=50, ge=1, le=200),
    session: Session = Depends(get_db),
) -> RootCauseAnalysisPage:
    total, items = list_root_cause_analyses(
        session,
        analysis_status=analysis_status,
        offset=offset,
        limit=limit,
    )
    return RootCauseAnalysisPage(
        total=total,
        offset=offset,
        limit=limit,
        items=items,
    )


@router.post(
    "/analyze",
    response_model=RootCauseAnalysisResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_analysis(
    payload: RootCauseRequest,
    session: Session = Depends(get_db),
) -> RootCauseAnalysisResponse:
    try:
        return analyze_root_cause(session, payload)
    except LookupError as error:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(error),
        ) from error
    except RootCauseServiceError as error:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail={
                "message": str(error),
                "analysis_id": error.analysis_id,
            },
        ) from error
    except ValueError as error:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=str(error),
        ) from error


@router.get(
    "/analyses/{analysis_id}",
    response_model=RootCauseAnalysisResponse,
)
def read_analysis(
    analysis_id: int,
    session: Session = Depends(get_db),
) -> RootCauseAnalysisResponse:
    response = get_root_cause_analysis(session, analysis_id)
    if response is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Root-cause analysis not found",
        )
    return response


@router.post(
    "/analyses/{analysis_id}/review",
    response_model=RootCauseAnalysisResponse,
)
def review_analysis(
    analysis_id: int,
    payload: RootCauseReviewRequest,
    session: Session = Depends(get_db),
) -> RootCauseAnalysisResponse:
    try:
        response = review_root_cause_analysis(session, analysis_id, payload)
    except ValueError as error:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(error),
        ) from error
    if response is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Root-cause analysis not found",
        )
    return response
