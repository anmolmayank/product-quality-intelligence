"""Semantic embedding, similarity, and clustering endpoints."""

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.config import get_settings
from app.db.session import get_db
from app.models import ClusterMembership, DefectCluster
from app.schemas.semantic import (
    ClusteringResponse,
    ClusterMembershipResponse,
    ClusterResponse,
    EmbeddingGenerationResponse,
    EmbeddingRequest,
    SimilaritySearchResponse,
)
from app.services.semantic.clustering import cluster_embedded_records
from app.services.semantic.embeddings import (
    EmbeddingUnavailable,
    FaissWorkerError,
    generate_embeddings,
    search_similar_records,
)

router = APIRouter(prefix="/semantic", tags=["semantic"])
cluster_router = APIRouter(prefix="/clusters", tags=["clusters"])


@router.post(
    "/embeddings",
    response_model=EmbeddingGenerationResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_embeddings(
    payload: EmbeddingRequest,
    session: Session = Depends(get_db),
) -> EmbeddingGenerationResponse:
    try:
        return generate_embeddings(session, payload.record_ids)
    except EmbeddingUnavailable as error:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(error),
        ) from error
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


@router.get(
    "/similar/{source_record_id}",
    response_model=SimilaritySearchResponse,
)
def find_similar_records(
    source_record_id: int,
    top_k: int = Query(default=10, ge=1, le=100),
    session: Session = Depends(get_db),
) -> SimilaritySearchResponse:
    try:
        return search_similar_records(session, source_record_id, top_k)
    except LookupError as error:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(error),
        ) from error
    except FaissWorkerError as error:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(error),
        ) from error
    except ValueError as error:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=str(error),
        ) from error


def _cluster_response(cluster: DefectCluster) -> ClusterResponse:
    return ClusterResponse(
        id=cluster.id,
        label=cluster.label,
        summary=cluster.summary,
        member_count=cluster.member_count,
        algorithm=cluster.algorithm,
        status=cluster.status,
        members=[
            ClusterMembershipResponse(
                source_record_id=membership.source_record_id,
                cluster_confidence=membership.cluster_confidence,
            )
            for membership in cluster.memberships
        ],
    )


@cluster_router.post("/rebuild", response_model=ClusteringResponse)
def rebuild_clusters(
    epsilon: float | None = Query(default=None, gt=0, le=2),
    min_samples: int | None = Query(default=None, ge=2),
    session: Session = Depends(get_db),
) -> ClusteringResponse:
    try:
        return cluster_embedded_records(session, epsilon, min_samples)
    except ValueError as error:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=str(error),
        ) from error


@cluster_router.get("", response_model=list[ClusterResponse])
def list_clusters(
    include_archived: bool = False,
    session: Session = Depends(get_db),
) -> list[ClusterResponse]:
    query = select(DefectCluster).options(
        selectinload(DefectCluster.memberships)
    )
    if not include_archived:
        query = query.where(DefectCluster.status == "active")
    clusters = session.scalars(query.order_by(DefectCluster.id)).all()
    return [_cluster_response(cluster) for cluster in clusters]


@cluster_router.get("/{cluster_id}", response_model=ClusterResponse)
def read_cluster(
    cluster_id: int,
    session: Session = Depends(get_db),
) -> ClusterResponse:
    cluster = session.scalar(
        select(DefectCluster)
        .options(selectinload(DefectCluster.memberships))
        .where(DefectCluster.id == cluster_id)
    )
    if cluster is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Cluster not found",
        )
    return _cluster_response(cluster)
