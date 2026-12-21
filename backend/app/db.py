import os

from sqlalchemy import create_engine, event, inspect, text
from sqlalchemy.orm import DeclarativeBase, sessionmaker
from sqlalchemy.pool import StaticPool

DATABASE_URL = os.environ.get("ALLERLOG_DB_URL", "sqlite:///./allerlog.db")


class Base(DeclarativeBase):
    pass


def make_engine(url: str = DATABASE_URL):
    kwargs = {"poolclass": StaticPool} if url == "sqlite://" else {}  # one shared in-memory DB
    engine = create_engine(url, connect_args={"check_same_thread": False}, **kwargs)

    # SQLite ignores foreign keys unless this is enabled per connection.
    @event.listens_for(engine, "connect")
    def _enable_fk(dbapi_conn, _record):
        dbapi_conn.execute("PRAGMA foreign_keys=ON")

    return engine


engine = make_engine()
SessionLocal = sessionmaker(bind=engine, autoflush=False)


def get_session():
    """FastAPI dependency: one session per request."""
    with SessionLocal() as session:
        yield session


# Columns added after first release. create_all() never alters existing tables, so add them here.
_ADDED_COLUMNS = {
    "meal_ingredients": [
        ("proposed_name", "VARCHAR(100)"),
        ("proposed_group", "VARCHAR(50)"),
        ("proposed_is_derivative", "BOOLEAN DEFAULT 0"),
    ],
}


def ensure_columns(eng=None) -> None:
    eng = eng or engine
    existing = inspect(eng)
    with eng.begin() as conn:
        for table, columns in _ADDED_COLUMNS.items():
            if not existing.has_table(table):
                continue
            have = {c["name"] for c in existing.get_columns(table)}
            for name, ddl in columns:
                if name not in have:
                    conn.execute(text(f"ALTER TABLE {table} ADD COLUMN {name} {ddl}"))
