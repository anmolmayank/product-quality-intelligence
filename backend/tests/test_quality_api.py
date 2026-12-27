from collections.abc import Iterator
from datetime import date, timedelta
from pathlib import Path
from typing import NoReturn

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, delete, select
from sqlalchemy.orm import Session

import app.models
from app.db.base import Base
from app.db.session import create_db_engine, get_db
from app.main import app
from app.models import (
    CapaAction,
    ClusterMembership,
    DefectCluster,
    FiveWhyStep,
    RootCauseAnalysis,
    SourceFile,
    SourceRecord,
    UploadBatch,
)
from app.schemas.quality import GeneratedRootCause


@pytest.fixture
def database_engine(tmp_path: Path) -> Iterator[Engine]:
    engine = create_db_engine(f"sqlite:///{tmp_path / 'quality.db'}")
    Base.metadata.create_all(engine)
    with Session(engine) as session:
        batch = UploadBatch(batch_reference="quality-batch")
        source_file = SourceFile(
            upload_batch=batch,
            original_filename="quality.csv",
            stored_filename="quality-upload",
            source_type="defect_report",
            total_records=4,
            valid_records=4,
            rejected_records=0,
        )
        session.add(source_file)
        session.flush()
        records = [
            SourceRecord(
                source_file=source_file,
                external_record_id="R-1",
                source_data='{"external_record_id": "R-1", "description": "Electric shock near seal"}',
                row_number=1,
                record_type="defect_report",
                original_description="Electric shock near seal",
                normalized_description="electric shock near seal",
                content_fingerprint="a" * 64,
            ),
            SourceRecord(
                source_file=source_file,
                external_record_id="R-2",
                source_data='{"external_record_id": "R-2", "description": "Seal leak"}',
                row_number=2,
                record_type="defect_report",
                original_description="Seal leak",
                normalized_description="seal leak",
                content_fingerprint="a" * 64,
            ),
            SourceRecord(
                source_file=source_file,
                external_record_id="R-3",
                source_data='{"external_record_id": "R-3", "description": "Battery fades"}',
                row_number=3,
                record_type="defect_report",
                original_description="Battery fades",
                normalized_description="battery fades",
                content_fingerprint="b" * 64,
            ),
        ]
        session.add_all(records)
        session.flush()
        session.add(
            SourceRecord(
                source_file=source_file,
                external_record_id="R-1",
                source_data='{"external_record_id": "R-1", "description": "Electric shock near seal"}',
                row_number=4,
                record_type="defect_report",
                original_description="Electric shock near seal",
                normalized_description="electric shock near seal",
                content_fingerprint="a" * 64,
                duplicate_of_id=records[0].id,
                is_duplicate=True,
            )
        )
        session.commit()
    yield engine
    engine.dispose()


@pytest.fixture
def client(database_engine: Engine) -> Iterator[TestClient]:
    def override_get_db() -> Iterator[Session]:
        with Session(database_engine) as session:
            yield session

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def generated_analysis(evidence_ids: list[int]) -> GeneratedRootCause:
    return GeneratedRootCause(
        evidence_sufficient=True,
        root_cause_assessment="The records support a seal installation issue.",
        paths=[
            {
                "path_number": 1,
                "steps": [
                    {
                        "why_number": 1,
                        "answer": "The seal was not seated consistently.",
                        "conclusion_type": "inference",
                        "evidence_record_ids": evidence_ids,
                    }
                ],
            }
        ],
    )


def test_quality_apis_preserve_evidence_and_gate_actions(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import app.services.root_cause as root_cause_service

    records = client.get("/api/v1/records")
    assert records.status_code == 200
    assert records.json()["total"] == 3
    assert len(records.json()["items"]) == 3
    assert records.json()["items"][0]["source_data"]["external_record_id"] in {
        "R-1",
        "R-2",
        "R-3",
    }
    search = client.get("/api/v1/records", params={"search": "seal"})
    assert search.status_code == 200
    assert search.json()["total"] == 2
    fingerprint = "a" * 64
    filtered_records = client.get(
        "/api/v1/records",
        params={
            "content_fingerprint": fingerprint,
            "offset": 1,
            "limit": 1,
        },
    )
    assert filtered_records.status_code == 200
    assert filtered_records.json()["total"] == 2
    assert len(filtered_records.json()["items"]) == 1
    assert filtered_records.json()["items"][0]["content_fingerprint"] == fingerprint
    with_duplicates = client.get(
        "/api/v1/records",
        params={
            "content_fingerprint": fingerprint,
            "include_duplicates": True,
        },
    )
    assert with_duplicates.status_code == 200
    assert with_duplicates.json()["total"] == 3
    assert sum(item["is_duplicate"] for item in with_duplicates.json()["items"]) == 1
    combined_filter = client.get(
        "/api/v1/records",
        params={
            "source_type": "defect_report",
            "search": "seal",
            "content_fingerprint": fingerprint,
            "include_duplicates": True,
        },
    )
    assert combined_filter.status_code == 200
    assert combined_filter.json()["total"] == 3
    assert client.get(
        "/api/v1/records",
        params={"content_fingerprint": "z" * 64},
    ).status_code == 422
    assert client.get("/api/v1/records/999").status_code == 404

    assessment = client.post("/api/v1/risks/records/1/assess")
    assert assessment.status_code == 201
    assert assessment.json()["frequency"] == 2
    assert assessment.json()["risk_category"] == "critical"
    assert assessment.json()["safety_escalation"] is True
    assert assessment.json()["risk_score"] == 100
    assert client.get("/api/v1/risks?category=critical").json()["total"] == 1
    assessment_id = assessment.json()["id"]
    assessment_detail = client.get(f"/api/v1/risks/{assessment_id}")
    assert assessment_detail.status_code == 200
    assert assessment_detail.json() == assessment.json()
    assert client.get("/api/v1/risks/999").status_code == 404
    assert client.post("/api/v1/risks/records/999/assess").status_code == 404

    summary = client.get("/api/v1/analytics/summary")
    assert summary.status_code == 200
    assert summary.json()["total_records"] == 4
    assert summary.json()["independent_records"] == 3
    assert summary.json()["duplicate_submissions"] == 1
    assert client.get("/api/v1/analytics/trends?days=30").status_code == 200
    assert client.get("/api/v1/analytics/pareto").json()[
        "total_independent_records"
    ] == 3

    monkeypatch.setattr(
        root_cause_service,
        "_generate_locally",
        lambda _prompt: generated_analysis([1, 2]),
    )
    analysis_response = client.post(
        "/api/v1/root-cause/analyze",
        json={"source_record_id": 1, "problem_statement": "Recurring seal issue"},
    )
    assert analysis_response.status_code == 201
    analysis = analysis_response.json()
    assert analysis["status"] == "pending_review"
    assert analysis["evidence_record_ids"] == [1, 2]
    analysis_id = analysis["id"]

    blocked_action = client.post(
        f"/api/v1/capa/analyses/{analysis_id}/actions",
        json={
            "action_type": "corrective",
            "title": "Correct seal placement",
            "description": "Update and control seal placement process",
            "owner": "Quality team",
            "priority": "high",
            "due_date": (date.today() + timedelta(days=14)).isoformat(),
            "success_criteria": "No leak in verification batch",
        },
    )
    assert blocked_action.status_code == 409

    review = client.post(
        f"/api/v1/root-cause/analyses/{analysis_id}/review",
        json={"decision": "approved", "reviewer": "Quality lead"},
    )
    assert review.status_code == 200
    assert review.json()["status"] == "approved"
    action_response = client.post(
        f"/api/v1/capa/analyses/{analysis_id}/actions",
        json={
            "action_type": "corrective",
            "title": "Correct seal placement",
            "description": "Update and control seal placement process",
            "owner": "Quality team",
            "priority": "high",
            "due_date": (date.today() + timedelta(days=14)).isoformat(),
            "success_criteria": "No leak in verification batch",
        },
    )
    assert action_response.status_code == 201
    action_id = action_response.json()["id"]
    for next_status in ("open", "in_progress", "implemented"):
        update = client.patch(
            f"/api/v1/capa/actions/{action_id}",
            json={"status": next_status, "changed_by": "Quality team"},
        )
        assert update.status_code == 200
    verify_without_evidence = client.patch(
        f"/api/v1/capa/actions/{action_id}",
        json={"status": "verified", "changed_by": "Quality team"},
    )
    assert verify_without_evidence.status_code == 409
    verified = client.patch(
        f"/api/v1/capa/actions/{action_id}",
        json={
            "status": "verified",
            "changed_by": "Quality team",
            "verification_evidence": "Two production lots passed leak testing",
        },
    )
    assert verified.status_code == 200
    assert verified.json()["status"] == "verified"
    assert len(verified.json()["history"]) == 5
    action_detail = client.get(f"/api/v1/capa/actions/{action_id}")
    assert action_detail.status_code == 200
    assert action_detail.json() == verified.json()
    assert client.get("/api/v1/capa/actions/999").status_code == 404
    capa_page = client.get("/api/v1/capa", params={"offset": 0, "limit": 10})
    assert capa_page.status_code == 200
    assert capa_page.json()["total"] == 1
    assert capa_page.json()["offset"] == 0
    assert capa_page.json()["limit"] == 10
    assert [item["id"] for item in capa_page.json()["items"]] == [action_id]
    assert capa_page.json()["items"][0]["status"] == "verified"
    assert client.get("/api/v1/analytics/capa").json()["status_counts"] == {
        "verified": 1
    }


def test_pareto_drilldown_keeps_independent_records_and_active_clusters(
    client: TestClient,
    database_engine: Engine,
) -> None:
    with Session(database_engine) as session:
        records = session.scalars(
            select(SourceRecord).order_by(SourceRecord.id)
        ).all()
        cluster_one = DefectCluster(
            label="Seal defects A",
            summary="First active seal cluster",
            member_count=2,
            status="active",
        )
        cluster_two = DefectCluster(
            label="Seal defects B",
            summary="Second active seal cluster",
            member_count=2,
            status="active",
        )
        archived_cluster = DefectCluster(
            label="Archived battery cluster",
            summary="Old grouping",
            member_count=1,
            status="archived",
        )
        duplicate_only_cluster = DefectCluster(
            label="Duplicate-only cluster",
            summary="Membership belongs only to a duplicate submission",
            member_count=1,
            status="active",
        )
        session.add_all(
            [cluster_one, cluster_two, archived_cluster, duplicate_only_cluster]
        )
        session.flush()
        record_ids = [record.id for record in records]
        cluster_ids = [cluster_one.id, cluster_two.id]
        session.add_all(
            [
                ClusterMembership(
                    cluster_id=cluster_one.id,
                    source_record_id=records[0].id,
                    cluster_confidence=0.9,
                ),
                ClusterMembership(
                    cluster_id=cluster_one.id,
                    source_record_id=records[1].id,
                    cluster_confidence=0.8,
                ),
                ClusterMembership(
                    cluster_id=cluster_two.id,
                    source_record_id=records[0].id,
                    cluster_confidence=0.7,
                ),
                ClusterMembership(
                    cluster_id=cluster_two.id,
                    source_record_id=records[3].id,
                    cluster_confidence=0.9,
                ),
                ClusterMembership(
                    cluster_id=archived_cluster.id,
                    source_record_id=records[2].id,
                    cluster_confidence=0.8,
                ),
                ClusterMembership(
                    cluster_id=duplicate_only_cluster.id,
                    source_record_id=records[3].id,
                    cluster_confidence=0.9,
                ),
            ]
        )
        session.commit()

    limited = client.get("/api/v1/analytics/pareto", params={"limit": 1})
    assert limited.status_code == 200
    limited_body = limited.json()
    assert limited_body["total_independent_records"] == 3
    assert len(limited_body["items"]) == 1
    assert limited_body["items"][0]["frequency"] == 2
    assert limited_body["items"][0]["source_record_ids"] == [
        record_ids[0],
        record_ids[1],
    ]
    assert limited_body["items"][0]["cluster_ids"] == sorted(cluster_ids)
    assert limited_body["items"][0]["cumulative_percent"] == 66.67

    complete = client.get("/api/v1/analytics/pareto", params={"limit": 2})
    assert complete.status_code == 200
    assert len(complete.json()["items"]) == 2
    assert complete.json()["items"][1]["source_record_ids"] == [record_ids[2]]
    assert complete.json()["items"][1]["cluster_ids"] == []
    assert complete.json()["items"][1]["cumulative_percent"] == 100


def test_severity_distribution_includes_zero_counts_and_excludes_duplicates(
    client: TestClient,
    database_engine: Engine,
) -> None:
    with Session(database_engine) as session:
        records = session.scalars(
            select(SourceRecord).order_by(SourceRecord.id)
        ).all()
        records[0].severity = "low"
        records[1].severity = "medium"
        records[2].severity = "high"
        records[3].severity = "unknown"
        source_file_id = records[0].source_file_id
        session.add_all(
            [
                SourceRecord(
                    source_file_id=source_file_id,
                    row_number=5,
                    record_type="defect_report",
                    original_description="Critical defect",
                    normalized_description="critical defect",
                    content_fingerprint="c" * 64,
                    severity="critical",
                ),
                SourceRecord(
                    source_file_id=source_file_id,
                    row_number=6,
                    record_type="defect_report",
                    original_description="Safety critical defect",
                    normalized_description="safety critical defect",
                    content_fingerprint="d" * 64,
                    severity="safety_critical",
                ),
            ]
        )
        session.commit()

    response = client.get("/api/v1/analytics/severity")
    assert response.status_code == 200
    assert response.json() == {
        "total_independent_records": 5,
        "counts": {
            "unknown": 0,
            "low": 1,
            "medium": 1,
            "high": 1,
            "critical": 1,
            "safety_critical": 1,
        },
    }


def test_severity_distribution_returns_zero_categories_for_empty_database(
    client: TestClient,
    database_engine: Engine,
) -> None:
    with Session(database_engine) as session:
        session.execute(
            delete(SourceRecord).where(SourceRecord.is_duplicate.is_(True))
        )
        session.execute(delete(SourceRecord))
        session.commit()

    response = client.get("/api/v1/analytics/severity")
    assert response.status_code == 200
    assert response.json() == {
        "total_independent_records": 0,
        "counts": {
            "unknown": 0,
            "low": 0,
            "medium": 0,
            "high": 0,
            "critical": 0,
            "safety_critical": 0,
        },
    }


def test_capa_action_listing_paginates_and_filters(
    client: TestClient,
    database_engine: Engine,
) -> None:
    with Session(database_engine) as session:
        analysis = RootCauseAnalysis(
            source_record_id=1,
            problem_statement="Test CAPA listing",
            status="approved",
            review_status="approved",
            evidence_record_ids=[1, 2],
            analysis_data={"evidence_sufficient": True},
            model_name="test-model",
            prompt_version="test-prompt",
        )
        session.add(analysis)
        session.flush()
        actions = [
            CapaAction(
                analysis_id=analysis.id,
                action_type="corrective",
                title=f"Action {index}",
                description="Test action",
                owner="Quality team",
                priority="medium",
                due_date=date(2026, 1, index),
                success_criteria="Test criterion",
                status=action_status,
            )
            for index, action_status in enumerate(
                ("planned", "open", "implemented"),
                start=1,
            )
        ]
        session.add_all(actions)
        session.commit()
        action_ids = [action.id for action in actions]

    first_page = client.get(
        "/api/v1/capa",
        params={"offset": 0, "limit": 2},
    )
    assert first_page.status_code == 200
    assert first_page.json()["total"] == 3
    assert first_page.json()["offset"] == 0
    assert first_page.json()["limit"] == 2
    assert [item["id"] for item in first_page.json()["items"]] == action_ids[:2]

    second_page = client.get(
        "/api/v1/capa",
        params={"offset": 2, "limit": 2},
    )
    assert second_page.status_code == 200
    assert second_page.json()["total"] == 3
    assert second_page.json()["offset"] == 2
    assert second_page.json()["limit"] == 2
    assert [item["id"] for item in second_page.json()["items"]] == action_ids[2:]

    status_page = client.get(
        "/api/v1/capa",
        params={"status": "open", "offset": 0, "limit": 10},
    )
    assert status_page.status_code == 200
    assert status_page.json()["total"] == 1
    assert [item["status"] for item in status_page.json()["items"]] == ["open"]

    empty_page = client.get(
        "/api/v1/capa",
        params={"status": "cancelled"},
    )
    assert empty_page.status_code == 200
    assert empty_page.json()["total"] == 0
    assert empty_page.json()["items"] == []

    assert client.get("/api/v1/capa", params={"limit": 201}).status_code == 422


def test_root_cause_analysis_listing_filters_and_paginates(
    client: TestClient,
    database_engine: Engine,
) -> None:
    empty_response = client.get("/api/v1/root-cause/analyses")
    assert empty_response.status_code == 200
    assert empty_response.json()["total"] == 0
    assert empty_response.json()["items"] == []

    statuses = [
        "running",
        "insufficient_evidence",
        "pending_review",
        "approved",
        "rejected",
        "failed",
    ]
    with Session(database_engine) as session:
        analyses = [
            RootCauseAnalysis(
                source_record_id=1,
                problem_statement=f"Status {analysis_status}",
                status=analysis_status,
                review_status=(
                    analysis_status
                    if analysis_status in {"approved", "rejected"}
                    else "pending"
                ),
                evidence_record_ids=[1, 2],
                analysis_data={"example": True},
                model_name="test-model",
                prompt_version="test-prompt",
            )
            for analysis_status in statuses
        ]
        session.add_all(analyses)
        session.flush()
        session.add(
            FiveWhyStep(
                analysis_id=analyses[2].id,
                path_number=1,
                why_number=1,
                question="Why did the seal leak?",
                answer="The seal was not seated evenly.",
                conclusion_type="inference",
                evidence_record_ids=[1, 2],
            )
        )
        session.commit()

    for analysis_status in statuses:
        response = client.get(
            "/api/v1/root-cause/analyses",
            params={"status": analysis_status},
        )
        assert response.status_code == 200
        body = response.json()
        assert body["total"] == 1
        assert body["offset"] == 0
        assert body["limit"] == 50
        assert len(body["items"]) == 1
        assert body["items"][0]["status"] == analysis_status

    pending = client.get(
        "/api/v1/root-cause/analyses",
        params={"status": "pending_review"},
    ).json()["items"][0]
    assert pending["steps"] == [
        {
            "path_number": 1,
            "why_number": 1,
            "question": "Why did the seal leak?",
            "answer": "The seal was not seated evenly.",
            "conclusion_type": "inference",
            "evidence_record_ids": [1, 2],
        }
    ]

    page = client.get(
        "/api/v1/root-cause/analyses",
        params={"offset": 1, "limit": 2},
    )
    assert page.status_code == 200
    assert page.json()["total"] == 6
    assert page.json()["offset"] == 1
    assert page.json()["limit"] == 2
    assert len(page.json()["items"]) == 2

    empty_page = client.get(
        "/api/v1/root-cause/analyses",
        params={"status": "running", "offset": 1, "limit": 5},
    )
    assert empty_page.status_code == 200
    assert empty_page.json()["total"] == 1
    assert empty_page.json()["items"] == []
    assert client.get(
        "/api/v1/root-cause/analyses",
        params={"limit": 201},
    ).status_code == 422


def test_root_cause_rejects_uncited_evidence_and_persists_failed_attempt(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import app.services.root_cause as root_cause_service

    monkeypatch.setattr(
        root_cause_service,
        "_generate_locally",
        lambda _prompt: generated_analysis([999]),
    )
    response = client.post(
        "/api/v1/root-cause/analyze",
        json={"source_record_id": 1, "problem_statement": "Recurring seal issue"},
    )
    assert response.status_code == 503
    analysis_id = response.json()["detail"]["analysis_id"]
    stored = client.get(f"/api/v1/root-cause/analyses/{analysis_id}")
    assert stored.status_code == 200
    assert stored.json()["status"] == "failed"
    assert "outside the retrieved evidence" in stored.json()["analysis_data"]["error"]


def test_insufficient_root_cause_evidence_does_not_call_model(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import app.services.root_cause as root_cause_service

    def should_not_generate(_prompt: str) -> GeneratedRootCause:
        pytest.fail("The local model must not run with one independent record")

    monkeypatch.setattr(root_cause_service, "_generate_locally", should_not_generate)
    response = client.post(
        "/api/v1/root-cause/analyze",
        json={"source_record_id": 3, "problem_statement": "Battery issue"},
    )
    assert response.status_code == 201
    assert response.json()["status"] == "insufficient_evidence"


def test_embedding_endpoint_reports_unavailable_local_model_explicitly(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import app.api.v1.endpoints.semantic as semantic_endpoint
    from app.services.semantic.embeddings import EmbeddingUnavailable

    def unavailable(*_args: object, **_kwargs: object) -> NoReturn:
        raise EmbeddingUnavailable("Local embedding model is unavailable")

    monkeypatch.setattr(semantic_endpoint, "generate_embeddings", unavailable)
    response = client.post(
        "/api/v1/semantic/embeddings",
        json={"record_ids": [1]},
    )
    assert response.status_code == 503
    assert response.json()["detail"] == "Local embedding model is unavailable"
