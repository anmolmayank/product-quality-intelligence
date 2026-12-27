"""Response schemas for PQI ingestion operations."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field, model_validator

SourceType = Literal["defect_report", "warranty_claim", "support_ticket"]
FileStatus = Literal[
    "uploaded",
    "validating",
    "validated",
    "validation_failed",
    "processing",
    "completed",
    "failed",
]
BatchStatus = Literal[
    "pending",
    "processing",
    "completed",
    "partially_failed",
    "failed",
]


class RowRejection(BaseModel):
    """Details why an individual CSV row was rejected."""

    row_number: int = Field(ge=1, description="One-based source row number.")
    reason: str = Field(min_length=1, description="Reason the row was rejected.")


class IndividualFileResult(BaseModel):
    """Validation and processing outcome for one uploaded CSV file."""

    source_file_id: int = Field(ge=1, description="Persistent source-file identifier.")
    original_filename: str = Field(min_length=1, description="Uploaded filename.")
    source_type: SourceType = Field(description="Quality-record source category.")
    status: FileStatus = Field(description="Current file processing status.")
    total_records: int = Field(ge=0, description="Number of data records examined.")
    valid_records: int = Field(ge=0, description="Number of valid data records.")
    rejected_records: int = Field(ge=0, description="Number of rejected records.")
    errors: list[str] = Field(
        default_factory=list,
        description="File-level validation errors.",
    )
    rejected_rows: list[RowRejection] = Field(
        default_factory=list,
        description="Row-level validation rejections.",
    )

    @model_validator(mode="after")
    def validate_record_counts(self) -> "IndividualFileResult":
        accounted_records = self.valid_records + self.rejected_records
        if accounted_records > self.total_records:
            raise ValueError(
                "valid_records and rejected_records cannot exceed total_records"
            )
        if self.status in {"validated", "completed", "validation_failed"}:
            if accounted_records != self.total_records:
                raise ValueError(
                    "terminal file statuses require all records to be accounted for"
                )
        return self


class BatchUploadResponse(BaseModel):
    """Summary of a batch upload containing up to five CSV files."""

    batch_reference: str = Field(
        min_length=1,
        max_length=36,
        description="Stable identifier for the upload batch.",
    )
    status: BatchStatus = Field(description="Overall batch processing status.")
    total_files: int = Field(
        ge=1,
        le=5,
        description="Number of files in this upload batch.",
    )
    successful_files: int = Field(
        ge=0,
        description="Number of files counted as successful so far.",
    )
    failed_files: int = Field(
        ge=0,
        description="Number of files counted as failed so far.",
    )
    files: list[IndividualFileResult] = Field(
        min_length=1,
        max_length=5,
        description="Individual file outcomes in this batch.",
    )

    @model_validator(mode="after")
    def validate_file_counts(self) -> "BatchUploadResponse":
        if len(self.files) != self.total_files:
            raise ValueError("total_files must match the number of files")
        if (
            self.successful_files > self.total_files
            or self.failed_files > self.total_files
        ):
            raise ValueError(
                "successful_files and failed_files cannot exceed total_files"
            )

        expected_successful_files = sum(
            file.status in {"validated", "completed"} for file in self.files
        )
        expected_failed_files = sum(
            file.status in {"validation_failed", "failed"} for file in self.files
        )
        if self.successful_files != expected_successful_files:
            raise ValueError(
                "successful_files must match the validated and completed files"
            )
        if self.failed_files != expected_failed_files:
            raise ValueError(
                "failed_files must match the validation_failed and failed files"
            )
        return self


class BatchFileSummary(BaseModel):
    source_file_id: int = Field(ge=1)
    original_filename: str = Field(min_length=1)
    source_type: SourceType
    status: FileStatus
    total_records: int = Field(ge=0)
    valid_records: int = Field(ge=0)
    rejected_records: int = Field(ge=0)


class IngestionBatchSummary(BaseModel):
    batch_reference: str = Field(min_length=1, max_length=36)
    status: BatchStatus
    created_at: datetime
    completed_at: datetime | None
    total_files: int = Field(ge=0, le=5)
    successful_files: int = Field(ge=0)
    failed_files: int = Field(ge=0)
    files: list[BatchFileSummary]


class IngestionBatchPage(BaseModel):
    total: int = Field(ge=0)
    offset: int = Field(ge=0)
    limit: int = Field(ge=1, le=100)
    items: list[IngestionBatchSummary]
