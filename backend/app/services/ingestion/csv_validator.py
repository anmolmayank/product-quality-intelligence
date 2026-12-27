"""Standalone validation for uploaded quality-record CSV files."""

import csv
from dataclasses import dataclass, field
from io import StringIO
from pathlib import Path


REQUIRED_HEADERS = frozenset({"external_record_id", "description"})


@dataclass
class ValidatedCSVRow:
    """A valid source row keyed by normalized header names."""

    row_number: int
    values: dict[str, str]


@dataclass
class RejectedCSVRow:
    """A source row rejected during validation."""

    row_number: int
    reason: str


@dataclass
class CSVValidationResult:
    """Validation output, including file-level errors and row-level outcomes."""

    filename: str
    valid_rows: list[ValidatedCSVRow] = field(default_factory=list)
    rejected_rows: list[RejectedCSVRow] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)

    @property
    def total_records(self) -> int:
        return self.valid_records + self.rejected_records

    @property
    def valid_records(self) -> int:
        return len(self.valid_rows)

    @property
    def rejected_records(self) -> int:
        return len(self.rejected_rows)


def validate_csv(filename: str, content: bytes) -> CSVValidationResult:
    """Validate a CSV payload without writing files or accessing persistence."""
    result = CSVValidationResult(filename=filename)

    if Path(filename).suffix.lower() != ".csv":
        result.errors.append("Unsupported file extension; expected .csv")
        return result

    try:
        decoded_content = content.decode("utf-8-sig")
    except UnicodeDecodeError:
        result.errors.append("Invalid encoding; expected UTF-8")
        return result

    if not decoded_content.strip():
        result.errors.append("CSV file is empty")
        return result

    reader = csv.reader(StringIO(decoded_content, newline=""), strict=True)
    try:
        original_headers = next(reader)
    except StopIteration:
        result.errors.append("CSV file is empty")
        return result
    except csv.Error as error:
        result.errors.append(f"Malformed CSV header: {error}")
        return result

    headers = [header.strip().lower() for header in original_headers]
    if any(not header for header in headers):
        result.errors.append("CSV headers must not be empty")
    if len(set(headers)) != len(headers):
        result.errors.append("CSV contains duplicate headers after normalization")

    missing_headers = REQUIRED_HEADERS.difference(headers)
    if missing_headers:
        result.errors.append(
            "Missing required headers: " + ", ".join(sorted(missing_headers))
        )
    if result.errors:
        return result

    while True:
        try:
            row = next(reader)
        except StopIteration:
            break
        except csv.Error as error:
            row_number = max(reader.line_num, 2)
            reason = f"Malformed CSV row: {error}"
            result.rejected_rows.append(
                RejectedCSVRow(row_number=row_number, reason=reason)
            )
            result.errors.append(reason)
            break

        row_number = reader.line_num
        if len(row) != len(headers):
            result.rejected_rows.append(
                RejectedCSVRow(
                    row_number=row_number,
                    reason=f"Expected {len(headers)} columns, found {len(row)}",
                )
            )
            continue

        result.valid_rows.append(
            ValidatedCSVRow(
                row_number=row_number,
                values=dict(zip(headers, row, strict=True)),
            )
        )

    return result