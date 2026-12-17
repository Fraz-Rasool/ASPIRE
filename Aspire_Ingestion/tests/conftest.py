"""Resolve the project package and keep temporary test data on the project drive."""
import sys
import pytest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from aspire_ingestion.environment import configure_storage

configure_storage()


@pytest.fixture
def isolated_queue(monkeypatch):
    """A test that only checks submission must not leave work for the next worker."""
    import app
    from sqlalchemy import create_engine
    from sqlalchemy.pool import StaticPool

    engine = create_engine("sqlite://", poolclass=StaticPool,
                           connect_args={"check_same_thread": False})
    try:
        app.Base.metadata.create_all(engine)
        monkeypatch.setattr(app, "engine", engine)
        yield
    finally:
        engine.dispose()
