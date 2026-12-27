
"""SQLAlchemy models for Product Quality Intelligence.

Importing this package registers every mapped model with the shared Base metadata.
"""

from app.models.upload_batch import UploadBatch
from app.models.source_file import SourceFile
from app.models.ingestion_job import IngestionJob
from app.models.source_record import SourceRecord
from app.models.intelligence import (
    CapaAction,
    CapaActionHistory,
    ClusterMembership,
    DefectCluster,
    FiveWhyStep,
    RecordEmbedding,
    RiskAssessment,
    RootCauseAnalysis,
)

__all__ = [
    "UploadBatch",
    "SourceFile",
    "IngestionJob",
    "SourceRecord",
    "RecordEmbedding",
    "DefectCluster",
    "ClusterMembership",
    "RiskAssessment",
    "RootCauseAnalysis",
    "FiveWhyStep",
    "CapaAction",
    "CapaActionHistory",
]
