from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, text
from sqlalchemy.exc import IntegrityError
import pytest

from app.core.config import get_settings


BACKEND_ROOT = Path(__file__).resolve().parents[1]
INITIAL_REVISION = "7c71137120d6"


def test_additive_migration_preserves_existing_ingestion_data(
    tmp_path: Path,
    monkeypatch,
) -> None:
    database_path = tmp_path / "existing-data.db"
    database_url = f"sqlite:///{database_path}"
    monkeypatch.setenv("DATABASE_URL", database_url)
    get_settings.cache_clear()
    alembic_config = Config(str(BACKEND_ROOT / "alembic.ini"))

    try:
        command.upgrade(alembic_config, INITIAL_REVISION)
        engine = create_engine(database_url)
        with engine.begin() as connection:
            connection.execute(
                text(
                    "INSERT INTO upload_batches "
                    "(batch_reference, status, created_at) "
                    "VALUES ('preserved-batch', 'pending', '2025-01-01 00:00:00')"
                )
            )
            connection.execute(
                text(
                    "INSERT INTO source_files "
                    "(batch_id, original_filename, stored_filename, source_type, "
                    "status, total_records, valid_records, rejected_records, uploaded_at) "
                    "VALUES (1, 'source.csv', 'stored-upload', 'defect_report', "
                    "'uploaded', 1, 1, 0, '2025-01-01 00:00:00')"
                )
            )
            connection.execute(
                text(
                    "INSERT INTO source_records "
                    "(source_file_id, external_record_id, row_number, record_type, "
                    "original_description, normalized_description, content_fingerprint, "
                    "duplicate_of_id, is_duplicate, created_at) "
                    "VALUES (1, 'ext-1', 2, 'defect_report', 'Original issue', "
                    "'original issue', :fingerprint, NULL, 0, '2025-01-01 00:00:00')"
                ),
                {"fingerprint": "a" * 64},
            )
        engine.dispose()

        command.upgrade(alembic_config, "head")

        migrated_engine = create_engine(database_url)
        with migrated_engine.connect() as connection:
            record = connection.execute(
                text(
                    "SELECT original_description, source_data, severity, "
                    "customer_impact, business_impact FROM source_records WHERE id=1"
                )
            ).one()
            source_file = connection.execute(
                text("SELECT content_type FROM source_files WHERE id=1")
            ).one()
            assert record == ("Original issue", "{}", "unknown", 1, 1)
            assert source_file == ("application/octet-stream",)
            assert connection.execute(
                text("SELECT COUNT(*) FROM alembic_version")
            ).scalar_one() == 1
        with pytest.raises(IntegrityError):
            with migrated_engine.begin() as connection:
                connection.execute(
                    text("UPDATE source_records SET severity='urgent' WHERE id=1")
                )
        with pytest.raises(IntegrityError):
            with migrated_engine.begin() as connection:
                connection.execute(
                    text("UPDATE source_records SET customer_impact=6 WHERE id=1")
                )
        migrated_engine.dispose()
    finally:
        get_settings.cache_clear()
