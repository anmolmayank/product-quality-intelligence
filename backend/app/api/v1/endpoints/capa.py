"""Corrective and preventive action endpoints."""

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models import CapaAction
from app.schemas.quality import (
    CapaActionCreate,
    CapaActionDetailResponse,
    CapaActionPage,
    CapaActionResponse,
    CapaActionUpdate,
)
from app.services.capa import (
    create_capa_action,
    get_capa_action,
    list_capa_actions,
    update_capa_action,
)

router = APIRouter(prefix="/capa", tags=["capa"])


@router.post(
    "/analyses/{analysis_id}/actions",
    response_model=CapaActionDetailResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_action(
    analysis_id: int,
    payload: CapaActionCreate,
    session: Session = Depends(get_db),
) -> CapaActionDetailResponse:
    try:
        action = create_capa_action(session, analysis_id, payload)
    except ValueError as error:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(error),
        ) from error
    if action is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Root-cause analysis not found",
        )
    return CapaActionDetailResponse.model_validate(action)


@router.patch(
    "/actions/{action_id}",
    response_model=CapaActionDetailResponse,
)
def update_action(
    action_id: int,
    payload: CapaActionUpdate,
    session: Session = Depends(get_db),
) -> CapaActionDetailResponse:
    try:
        action = update_capa_action(session, action_id, payload)
    except ValueError as error:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(error),
        ) from error
    if action is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="CAPA action not found",
        )
    return CapaActionDetailResponse.model_validate(action)


@router.get(
    "/actions/{action_id}",
    response_model=CapaActionDetailResponse,
)
def read_action(
    action_id: int,
    session: Session = Depends(get_db),
) -> CapaActionDetailResponse:
    action = get_capa_action(session, action_id)
    if action is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="CAPA action not found",
        )
    return CapaActionDetailResponse.model_validate(action)


@router.get("", response_model=CapaActionPage)
def read_actions(
    action_status: str | None = Query(
        default=None,
        alias="status",
        pattern="^(planned|open|in_progress|implemented|verified|ineffective|cancelled)$",
    ),
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=50, ge=1, le=200),
    session: Session = Depends(get_db),
) -> CapaActionPage:
    total, actions = list_capa_actions(
        session,
        action_status=action_status,
        offset=offset,
        limit=limit,
    )
    return CapaActionPage(
        total=total,
        offset=offset,
        limit=limit,
        items=[CapaActionResponse.model_validate(action) for action in actions],
    )
