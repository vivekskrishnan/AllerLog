import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.db import Base, get_session, make_engine
from app.main import app
from app.seed import seed


@pytest.fixture(autouse=True)
def no_llm(monkeypatch):
    """Tests never call Gemini, even when a real key is in .env."""
    from app import config
    monkeypatch.setattr(config, "GEMINI_API_KEY", "")


@pytest.fixture
def engine():
    engine = make_engine("sqlite://")
    Base.metadata.create_all(engine)
    with Session(engine, autoflush=False) as s:
        seed(s)
    return engine


@pytest.fixture
def session(engine):
    # autoflush=False matches the app's SessionLocal, so tests catch a missing flush()
    with Session(engine, autoflush=False) as s:
        yield s


@pytest.fixture
def client(engine):
    """API client wired to the seeded in-memory DB (lifespan is skipped on purpose)."""
    def override():
        with Session(engine, autoflush=False) as s:
            yield s

    app.dependency_overrides[get_session] = override
    yield TestClient(app)
    app.dependency_overrides.clear()
