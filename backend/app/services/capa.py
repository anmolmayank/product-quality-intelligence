"""Corrective and preventive action lifecycle management."""

from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.models import CapaAction, CapaActionHistory, RootCauseAnalysis
from app.schemas.quality import CapaActionCreate, CapaActionUpdate

ALLOWED_TRANSITIONS = {
    "planned": {"open", "cancelled"},
    "open": {"in_progress", "cancelled"},
    "in_progress": {"implemented", "cancelled"},
    "implemented": {"verified", "ineffective"},
    "ineffective": {"in_progress", "cancelled"},
    "verified": set(),
    "cancelled": set(),
}


def _action_for_response(session: Session, action_id: int) -> CapaAction | None:
    return session.scalar(
        select(CapaAction)
        .options(selectinload(CapaAction.history))
        .where(CapaAction.id == action_id)
    )


def get_capa_action(session: Session, action_id: int) -> CapaAction | None:
    return _action_for_response(session, action_id)


def create_capa_action(
    session: Session,
    analysis_id: int,
    payload: CapaActionCreate,
) -> CapaAction | None:
    analysis = session.get(RootCauseAnalysis, analysis_id)
    if analysis is None:
        return None
    if analysis.status != "approved" or analysis.review_status != "approved":
        raise ValueError(
            "CAPA actions may be created only from a human-approved analysis"
        )

    action = CapaAction(
        analysis_id=analysis_id,
        action_type=payload.action_type,
        title=payload.title,
        description=payload.description,
        owner=payload.owner,
        priority=payload.priority,
        due_date=payload.due_date,
        success_criteria=payload.success_criteria,
        status="planned",
    )
    session.add(action)
    session.flush()
    session.add(
        CapaActionHistory(
            action_id=action.id,
            previous_status=None,
            new_status="planned",
            changed_by=payload.owner,
            note="Action created",
        )
    )
    session.commit()
    return _action_for_response(session, action.id)


def update_capa_action(
    session: Session,
    action_id: int,
    update: CapaActionUpdate,
) -> CapaAction | None:
    action = session.get(CapaAction, action_id)
    if action is None:
        return None
    if update.status not in ALLOWED_TRANSITIONS[action.status]:
        raise ValueError(
            f"CAPA status cannot transition from {action.status} to {update.status}"
        )
    if update.status == "verified" and not (
        update.verification_evidence
        and update.verification_evidence.strip()
    ):
        raise ValueError("Verification evidence is required to mark a CAPA verified")

    previous_status = action.status
    action.status = update.status
    action.verification_evidence = update.verification_evidence
    session.add(
        CapaActionHistory(
            action=action,
            previous_status=previous_status,
            new_status=update.status,
            changed_by=update.changed_by,
            note=update.note,
            verification_evidence=update.verification_evidence,
        )
    )
    session.commit()
    return _action_for_response(session, action_id)


def list_capa_actions(
    session: Session,
    *,
    action_status: str | None,
    offset: int,
    limit: int,
) -> tuple[int, list[CapaAction]]:
    query = select(CapaAction)
    count_query = select(func.count(CapaAction.id))
    if action_status is not None:
        query = query.where(CapaAction.status == action_status)
        count_query = count_query.where(CapaAction.status == action_status)
    total = session.scalar(count_query) or 0
    actions = session.scalars(
        query.order_by(CapaAction.due_date, CapaAction.id)
        .offset(offset)
        .limit(limit)
    ).all()
    return total, actions
