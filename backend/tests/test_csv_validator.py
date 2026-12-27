import pytest

from app.services.ingestion.csv_validator import validate_csv


def test_valid_csv_normalizes_headers_and_preserves_values() -> None:
    content = (
        " External_Record_ID , DESCRIPTION \n"
        "  ticket-1  ,  Pump leaks  \n"
    ).encode()

    result = validate_csv("records.csv", content)

    assert result.errors == []
    assert result.total_records == 1
    assert result.valid_records == 1
    assert result.rejected_records == 0
    assert result.valid_rows[0].row_number == 2
    assert result.valid_rows[0].values == {
        "external_record_id": "  ticket-1  ",
        "description": "  Pump leaks  ",
    }


def test_valid_csv_supports_utf8_bom() -> None:
    result = validate_csv(
        "records.CSV",
        b"\xef\xbb\xbfexternal_record_id,description\nid-1,caf\xc3\xa9\n",
    )

    assert result.valid_records == 1
    assert result.valid_rows[0].values["description"] == "café"


@pytest.mark.parametrize(
    ("content", "expected_error"),
    [
        (b"description\nLeak\n", "external_record_id"),
        (b"external_record_id, description,description\nid,Leak,Again\n", "duplicate"),
        (b"external_record_id, \nd,Leak\n", "empty"),
    ],
)
def test_invalid_headers_are_rejected(content: bytes, expected_error: str) -> None:
    result = validate_csv("records.csv", content)

    assert result.valid_records == 0
    assert result.rejected_records == 0
    assert any(expected_error in error.lower() for error in result.errors)


@pytest.mark.parametrize(
    ("filename", "content", "expected_error"),
    [
        ("records.txt", b"external_record_id,description\nid,Leak\n", "extension"),
        ("records.csv", b"", "empty"),
        ("records.csv", b"\xef\xbb\xbf", "empty"),
        ("records.csv", b"\xff\xfeinvalid", "encoding"),
    ],
)
def test_file_level_invalid_inputs(
    filename: str,
    content: bytes,
    expected_error: str,
) -> None:
    result = validate_csv(filename, content)

    assert result.total_records == 0
    assert result.valid_rows == []
    assert result.rejected_rows == []
    assert any(expected_error in error.lower() for error in result.errors)


def test_inconsistent_rows_are_rejected_independently() -> None:
    content = (
        b"external_record_id,description\n"
        b"id-1,Valid row\n"
        b"id-2,Too,many columns\n"
        b"id-3\n"
        b"id-4,Also valid\n"
    )

    result = validate_csv("records.csv", content)

    assert result.total_records == 4
    assert result.valid_records == 2
    assert result.rejected_records == 2
    assert [row.row_number for row in result.valid_rows] == [2, 5]
    assert [row.row_number for row in result.rejected_rows] == [3, 4]
    assert all("columns" in row.reason for row in result.rejected_rows)


def test_malformed_csv_preserves_rows_parsed_before_error() -> None:
    content = (
        b"external_record_id,description\n"
        b"id-1,Valid row\n"
        b'id-2,"Unclosed quote\n'
    )

    result = validate_csv("records.csv", content)

    assert result.valid_records == 1
    assert result.rejected_records == 1
    assert result.valid_rows[0].values["external_record_id"] == "id-1"
    assert result.rejected_rows[0].row_number == 3
    assert "malformed csv" in result.rejected_rows[0].reason.lower()


def test_duplicate_headers_after_normalization_are_rejected() -> None:
    result = validate_csv(
        "records.csv",
        b"external_record_id,description, Description \nid,Leak,Also leak\n",
    )

    assert result.valid_records == 0
    assert result.rejected_records == 0
    assert any("duplicate headers" in error.lower() for error in result.errors)