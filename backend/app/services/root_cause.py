"""Evidence retrieval and local Ollama-backed Five-Why analysis."""

import json
import logging
import time
from datetime import datetime, timezone
from typing import Any
from urllib.error import URLError
from urllib.request import Request, urlopen

from pydantic import ValidationError
from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.core.config import get_settings
from app.models import (
    ClusterMembership,
    DefectCluster,
    FiveWhyStep,
    RootCauseAnalysis,
    SourceRecord,
)
from app.schemas.quality import (
    GeneratedRootCause,
    RootCauseAnalysisResponse,
    RootCauseRequest,
    RootCauseReviewRequest,
)

PROMPT_VERSION = "five-why-v1"
logger = logging.getLogger(__name__)


class RootCauseServiceError(RuntimeError):
    """Raised when local generation fails after an auditable attempt is stored."""

    def __init__(self, message: str, analysis_id: int) -> None:
        super().__init__(message)
        self.analysis_id = analysis_id


def _retrieve_evidence(
    session: Session,
    request: RootCauseRequest,
) -> list[SourceRecord]:
    if request.cluster_id is not None:
        cluster = session.get(DefectCluster, request.cluster_id)
        if cluster is None:
            raise LookupError(f"Unknown cluster ID: {request.cluster_id}")
        return session.scalars(
            select(SourceRecord)
            .join(
                ClusterMembership,
                ClusterMembership.source_record_id == SourceRecord.id,
            )
            .where(
                ClusterMembership.cluster_id == cluster.id,
                SourceRecord.is_duplicate.is_(False),
            )
            .order_by(SourceRecord.id)
            .limit(50)
        ).all()

    record = session.get(SourceRecord, request.source_record_id)
    if record is None:
        raise LookupError(f"Unknown source record ID: {request.source_record_id}")
    canonical = record.duplicate_of if record.is_duplicate else record
    if canonical is None:
        return []
    return session.scalars(
        select(SourceRecord)
        .where(
            SourceRecord.content_fingerprint == canonical.content_fingerprint,
            SourceRecord.is_duplicate.is_(False),
        )
        .order_by(SourceRecord.id)
        .limit(50)
    ).all()


def _prompt(
    problem_statement: str,
    evidence: list[SourceRecord],
) -> str:
    evidence_text = "\n".join(
        (
            f"Record ID: {record.id}; type: {record.record_type}; "
            f"severity: {record.severity}; "
            f"customer impact: {record.customer_impact}; "
            f"business impact: {record.business_impact}; "
            f"description: {record.original_description[:2000]}"
        )
        for record in evidence
    )
    return f"""Perform evidence-based Five-Why analysis for this quality problem.
Use only the supplied records. Do not invent causes, facts, citations, or details.
Return insufficient evidence with no causal paths when the records do not support
a conclusion. Paths may stop before five Whys. Every Why must cite one or more
supplied record IDs and classify the conclusion as fact, inference, or hypothesis.
Never present a hypothesis as a verified root cause. Do not determine safety
criticality; that is handled by deterministic application rules.

Problem: {problem_statement}

Evidence:
{evidence_text}
"""


def _generate_locally(prompt: str) -> GeneratedRootCause:
    settings = get_settings()
    request_body = json.dumps(
        {
            "model": settings.OLLAMA_MODEL,
            "prompt": prompt,
            "stream": False,
            "think": False,
            "format": GeneratedRootCause.model_json_schema(),
            "options": {"temperature": 0},
        }
    ).encode("utf-8")
    request = Request(
        f"{settings.OLLAMA_BASE_URL.rstrip('/')}/api/generate",
        data=request_body,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    started_at = time.perf_counter()
    try:
        with urlopen(request, timeout=120) as response:
            payload: dict[str, Any] = json.load(response)
        if not isinstance(payload, dict) or not isinstance(payload.get("response"), str):
            raise TypeError("Ollama returned an invalid response envelope")
        generated_json = payload["response"]
        generated = GeneratedRootCause.model_validate_json(generated_json)
    except (
        URLError,
        TimeoutError,
        KeyError,
        TypeError,
        json.JSONDecodeError,
        ValidationError,
    ) as error:
        logger.warning(
            "local_ollama_generation_failed",
            extra={"elapsed_ms": round((time.perf_counter() - started_at) * 1000, 3)},
        )
        raise RuntimeError(f"Local Ollama analysis failed: {error}") from error
    logger.info(
        "local_ollama_generation_complete",
        extra={"elapsed_ms": round((time.perf_counter() - started_at) * 1000, 3)},
    )
    return generated


def _analysis_response(
    analysis: RootCauseAnalysis,
) -> RootCauseAnalysisResponse:
    return RootCauseAnalysisResponse(
        id=analysis.id,
        cluster_id=analysis.cluster_id,
        source_record_id=analysis.source_record_id,
        problem_statement=analysis.problem_statement,
        status=analysis.status,  # type: ignore[arg-type]
        review_status=analysis.review_status,  # type: ignore[arg-type]
        evidence_record_ids=analysis.evidence_record_ids,
        analysis_data=analysis.analysis_data,
        model_name=analysis.model_name,
        prompt_version=analysis.prompt_version,
        generated_at=analysis.generated_at,
        approved_at=analysis.approved_at,
        steps=[
            {
                "path_number": step.path_number,
                "why_number": step.why_number,
                "question": step.question,
                "answer": step.answer,
                "conclusion_type": step.conclusion_type,
                "evidence_record_ids": step.evidence_record_ids,
            }
            for step in analysis.steps
        ],
    )


def analyze_root_cause(
    session: Session,
    request: RootCauseRequest,
) -> RootCauseAnalysisResponse:
    evidence = _retrieve_evidence(session, request)
    target = {
        "cluster_id": request.cluster_id,
        "source_record_id": request.source_record_id,
    }
    settings = get_settings()
    if len(evidence) < 2:
        analysis = RootCauseAnalysis(
            **target,
            problem_statement=request.problem_statement,
            status="insufficient_evidence",
            review_status="pending",
            evidence_record_ids=[record.id for record in evidence],
            analysis_data={
                "evidence_sufficient": False,
                "root_cause_assessment": (
                    "Insufficient independent source evidence is available "
                    "to support a causal analysis."
                ),
                "missing_evidence": [
                    "At least two independent source records are required."
                ],
                "paths": [],
            },
            model_name=settings.OLLAMA_MODEL,
            prompt_version=PROMPT_VERSION,
        )
        session.add(analysis)
        session.commit()
        session.refresh(analysis)
        return _analysis_response(analysis)

    analysis = RootCauseAnalysis(
        **target,
        problem_statement=request.problem_statement,
        status="running",
        review_status="pending",
        evidence_record_ids=[record.id for record in evidence],
        analysis_data={},
        model_name=settings.OLLAMA_MODEL,
        prompt_version=PROMPT_VERSION,
    )
    session.add(analysis)
    session.commit()
    session.refresh(analysis)

    try:
        generated = _generate_locally(_prompt(request.problem_statement, evidence))
        allowed_evidence_ids = set(analysis.evidence_record_ids)
        cited_ids = {
            evidence_id
            for path in generated.paths
            for step in path.steps
            for evidence_id in step.evidence_record_ids
        }
        if not cited_ids.issubset(allowed_evidence_ids):
            raise ValueError("Analysis cited records outside the retrieved evidence")

        analysis.analysis_data = generated.model_dump(mode="json")
        analysis.status = (
            "pending_review" if generated.evidence_sufficient else "insufficient_evidence"
        )
        for path in generated.paths:
            for step in path.steps:
                analysis.steps.append(
                    FiveWhyStep(
                        path_number=path.path_number,
                        why_number=step.why_number,
                        question=f"Why {step.why_number}?",
                        answer=step.answer,
                        conclusion_type=step.conclusion_type,
                        evidence_record_ids=step.evidence_record_ids,
                    )
                )
        session.commit()
        session.refresh(analysis)
    except (RuntimeError, ValueError) as error:
        session.rollback()
        failed_analysis = session.get(RootCauseAnalysis, analysis.id)
        if failed_analysis is not None:
            failed_analysis.status = "failed"
            failed_analysis.analysis_data = {"error": str(error)}
            session.commit()
        raise RootCauseServiceError(str(error), analysis.id) from error

    return _analysis_response(analysis)


def get_root_cause_analysis(
    session: Session,
    analysis_id: int,
) -> RootCauseAnalysisResponse | None:
    analysis = session.scalar(
        select(RootCauseAnalysis)
        .options(selectinload(RootCauseAnalysis.steps))
        .where(RootCauseAnalysis.id == analysis_id)
    )
    return _analysis_response(analysis) if analysis is not None else None


def list_root_cause_analyses(
    session: Session,
    *,
    analysis_status: str | None,
    offset: int,
    limit: int,
) -> tuple[int, list[RootCauseAnalysisResponse]]:
    query = select(RootCauseAnalysis).options(
        selectinload(RootCauseAnalysis.steps)
    )
    count_query = select(func.count(RootCauseAnalysis.id))
    if analysis_status is not None:
        condition = RootCauseAnalysis.status == analysis_status
        query = query.where(condition)
        count_query = count_query.where(condition)

    total = session.scalar(count_query) or 0
    analyses = session.scalars(
        query.order_by(
            RootCauseAnalysis.generated_at.desc(),
            RootCauseAnalysis.id.desc(),
        )
        .offset(offset)
        .limit(limit)
    ).all()
    return total, [_analysis_response(analysis) for analysis in analyses]


def review_root_cause_analysis(
    session: Session,
    analysis_id: int,
    review: RootCauseReviewRequest,
) -> RootCauseAnalysisResponse | None:
    analysis = session.scalar(
        select(RootCauseAnalysis)
        .options(selectinload(RootCauseAnalysis.steps))
        .where(RootCauseAnalysis.id == analysis_id)
    )
    if analysis is None:
        return None
    if analysis.status != "pending_review":
        raise ValueError("Only evidence-supported analyses can be reviewed")

    if review.decision == "approved":
        for step in analysis.steps:
            if not step.evidence_record_ids:
                raise ValueError("Every approved conclusion must cite evidence")
        analysis.status = "approved"
        analysis.review_status = "approved"
        analysis.approved_at = datetime.now(timezone.utc)
    else:
        analysis.status = "rejected"
        analysis.review_status = "rejected"
    analysis.analysis_data = {
        **analysis.analysis_data,
        "human_review": {
            "decision": review.decision,
            "reviewer": review.reviewer,
            "note": review.note,
        },
    }
    session.commit()
    session.refresh(analysis)
    return _analysis_response(analysis)
