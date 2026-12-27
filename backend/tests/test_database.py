from collections.abc import Iterator
from pathlib import Path

import pytest
from sqlalchemy import ForeignKey, Integer, String, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Mapped, Session, mapped_column, sessionmaker

from app.db.base import Base
from app.db.session import get_db, create_db_engine


class Parent(Base):
    __tablename__ = "test_parents"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)


class Child(Base):
    __tablename__ = "test_children"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    parent_id: Mapped[int] = mapped_column(ForeignKey("test_parents.id"))
    name: Mapped[str] = mapped_column(String)


def test_engine_connectivity_with_temp_database(tmp_path: Path) -> None:
    database_path = tmp_path / "database" / "test.db"
    engine = create_db_engine(f"sqlite:///{database_path}")

    with engine.connect() as connection:
        assert connection.execute(text("SELECT 1")).scalar_one() == 1

    assert database_path.parent.is_dir()
    engine.dispose()


def test_session_creation_and_cleanup(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    engine = create_db_engine(f"sqlite:///{tmp_path / 'session.db'}")
    test_session_factory = sessionmaker(
        bind=engine,
        autoflush=False,
        autocommit=False,
    )
    monkeypatch.setattr("app.db.session.SessionLocal", test_session_factory)

    generator: Iterator[Session] = get_db()
    db = next(generator)

    assert isinstance(db, Session)
    db.execute(text("SELECT 1"))
    assert db.in_transaction()

    with pytest.raises(StopIteration):
        next(generator)

    assert not db.in_transaction()
    engine.dispose()


def test_sqlite_foreign_keys_are_enforced(tmp_path: Path) -> None:
    engine = create_db_engine(f"sqlite:///{tmp_path / 'foreign_keys.db'}")
    Base.metadata.create_all(engine)

    with engine.connect() as connection:
        assert connection.execute(text("PRAGMA foreign_keys")).scalar_one() == 1

    with Session(engine) as session:
        session.add(Child(parent_id=999, name="orphan"))

        with pytest.raises(IntegrityError):
            session.commit()

    engine.dispose()