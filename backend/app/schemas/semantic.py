"""Semantic search, embedding, and clustering schemas."""

from pydantic import BaseModel, Field


class EmbeddingRequest(BaseModel):
    record_ids: list[int] | None = Field(
        default=None,
        min_length=1,
        max_length=1000,
        description="Records to embed; omit to process all eligible records.",
    )


class EmbeddingGenerationResponse(BaseModel):
    model_name: str
    requested_records: int
    embedded_records: int
    elapsed_ms: float = Field(ge=0)


class SimilarRecord(BaseModel):
    source_record_id: int
    external_record_id: str | None
    record_type: str
    description: str
    similarity_score: float = Field(ge=-1, le=1)


class SimilaritySearchResponse(BaseModel):
    query_record_id: int
    model_name: str
    retrieval_method: str
    elapsed_ms: float = Field(ge=0)
    results: list[SimilarRecord]


class ClusterMembershipResponse(BaseModel):
    source_record_id: int
    cluster_confidence: float = Field(ge=0, le=1)


class ClusterResponse(BaseModel):
    id: int
    label: str
    summary: str
    member_count: int
    algorithm: str
    status: str
    members: list[ClusterMembershipResponse]


class ClusteringResponse(BaseModel):
    clusters_created: int
    clustered_records: int
    unclustered_records: int
    epsilon: float
    min_samples: int
    elapsed_ms: float = Field(ge=0)
    clusters: list[ClusterResponse]
