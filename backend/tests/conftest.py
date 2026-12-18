import pytest
from sqlalchemy.orm import Session

from app.db import Base, make_engine
from app.seed import seed


@pytest.fixture
def engine():
    engine = make_engine("sqlite://")
    Base.metadata.create_all(engine)
    with Session(engine) as s:
        seed(s)
    return engine


@pytest.fixture
def session(engine):
    with Session(engine) as s:
        yield s
