"""DBSCAN clustering over persisted sentence vectors."""

import re
import time
from collections import Counter

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models import (
    ClusterMembership,
    DefectCluster,
    RecordEmbedding,
    SourceRecord,
)
from app.schemas.semantic import (
    ClusterMembershipResponse,
    ClusterResponse,
    ClusteringResponse,
)
from app.services.semantic.embeddings import cosine_similarity


def _record_label(records: list[SourceRecord]) -> str:
    words = Counter(
        word
        for record in records
        for word in re.findall(r"[a-z0-9]{3,}", record.normalized_description or "")
    )
    common = [word for word, _ in words.most_common(4)]
    return " / ".join(common) if common else "Related quality records"


def _dbscan_labels(
    vectors: list[list[float]],
    epsilon: float,
    min_samples: int,
) -> tuple[list[int], list[list[int]]]:
    neighbors = [[index] for index in range(len(vectors))]
    for index, vector in enumerate(vectors):
        for other_index in range(index + 1, len(vectors)):
            if 1.0 - cosine_similarity(vector, vectors[other_index]) <= epsilon:
                neighbors[index].append(other_index)
                neighbors[other_index].append(index)

    labels = [-2] * len(vectors)
    clusters: list[list[int]] = []

    for index in range(len(vectors)):
        if labels[index] != -2:
            continue
        if len(neighbors[index]) < min_samples:
            labels[index] = -1
            continue

        cluster_index = len(clusters)
        clusters.append([])
        labels[index] = cluster_index
        queue = list(neighbors[index])
        queued = set(queue)
        cursor = 0
        while cursor < len(queue):
            candidate = queue[cursor]
            cursor += 1
            if labels[candidate] == -1:
                labels[candidate] = cluster_index
                clusters[cluster_index].append(candidate)
            if labels[candidate] != -2:
                continue
            labels[candidate] = cluster_index
            clusters[cluster_index].append(candidate)
            if len(neighbors[candidate]) >= min_samples:
                for neighbor in neighbors[candidate]:
                    if neighbor not in queued:
                        queue.append(neighbor)
                        queued.add(neighbor)
        if index not in clusters[cluster_index]:
            clusters[cluster_index].insert(0, index)

    return labels, neighbors


def cluster_embedded_records(
    session: Session,
    epsilon: float | None = None,
    min_samples: int | None = None,
) -> ClusteringResponse:
    started_at = time.perf_counter()
    settings = get_settings()
    selected_epsilon = settings.DBSCAN_EPSILON if epsilon is None else epsilon
    selected_min_samples = settings.DBSCAN_MIN_SAMPLES if min_samples is None else min_samples
    if not 0 < selected_epsilon <= 2:
        raise ValueError("epsilon must be greater than 0 and no greater than 2")
    if selected_min_samples < 2:
        raise ValueError("min_samples must be at least 2")

    records = session.scalars(
        select(SourceRecord)
        .join(RecordEmbedding)
        .where(
            RecordEmbedding.model_name == settings.EMBEDDING_MODEL,
            SourceRecord.is_duplicate.is_(False),
        )
        .order_by(SourceRecord.id)
    ).all()
    embeddings_by_record_id = {
        embedding.source_record_id: embedding.vector_json
        for embedding in session.scalars(
            select(RecordEmbedding).where(
                RecordEmbedding.model_name == settings.EMBEDDING_MODEL
            )
        ).all()
    }
    vectors = [embeddings_by_record_id[record.id] for record in records]
    labels, neighbors = _dbscan_labels(
        vectors,
        selected_epsilon,
        selected_min_samples,
    )
    grouped: dict[int, list[int]] = {}
    for index, label in enumerate(labels):
        if label >= 0:
            grouped.setdefault(label, []).append(index)

    for previous_cluster in session.scalars(
        select(DefectCluster).where(DefectCluster.status == "active")
    ).all():
        previous_cluster.status = "archived"

    created_clusters: list[DefectCluster] = []
    for indices in grouped.values():
        members = [records[index] for index in indices]
        cluster = DefectCluster(
            label=_record_label(members),
            summary=f"Deterministic DBSCAN group of {len(members)} quality records.",
            algorithm="dbscan",
            algorithm_parameters={
                "epsilon": selected_epsilon,
                "min_samples": selected_min_samples,
                "embedding_model": settings.EMBEDDING_MODEL,
            },
            member_count=len(members),
            status="active",
        )
        session.add(cluster)
        session.flush()
        for index in indices:
            confidence = min(1.0, len(neighbors[index]) / selected_min_samples)
            session.add(
                ClusterMembership(
                    cluster_id=cluster.id,
                    source_record_id=records[index].id,
                    cluster_confidence=confidence,
                )
            )
        created_clusters.append(cluster)

    session.commit()
    response_clusters = [
        ClusterResponse(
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
                for membership in session.scalars(
                    select(ClusterMembership)
                    .where(ClusterMembership.cluster_id == cluster.id)
                    .order_by(ClusterMembership.source_record_id)
                ).all()
            ],
        )
        for cluster in created_clusters
    ]
    clustered_record_count = sum(len(indices) for indices in grouped.values())
    return ClusteringResponse(
        clusters_created=len(grouped),
        clustered_records=clustered_record_count,
        unclustered_records=len(records) - clustered_record_count,
        epsilon=selected_epsilon,
        min_samples=selected_min_samples,
        elapsed_ms=(time.perf_counter() - started_at) * 1000,
        clusters=response_clusters,
    )
