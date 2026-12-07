from collections.abc import Generator
from functools import lru_cache

from sqlalchemy import Engine, create_engine, event
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import get_settings


def build_engine(database_url: str) -> Engine:
    connect_args: dict[str, object] = {}
    is_sqlite = database_url.startswith("sqlite")
    if is_sqlite:
        connect_args["check_same_thread"] = False

    engine = create_engine(database_url, connect_args=connect_args, pool_pre_ping=True)

    if is_sqlite:
        @event.listens_for(engine, "connect")
        def enable_sqlite_constraints(dbapi_connection: object, connection_record: object) -> None:
            cursor = dbapi_connection.cursor()  # type: ignore[attr-defined]
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.execute("PRAGMA busy_timeout=5000")
            cursor.close()

    return engine


@lru_cache
def _engine_for_url(database_url: str) -> Engine:
    return build_engine(database_url)


@lru_cache
def _session_factory_for_url(database_url: str) -> sessionmaker[Session]:
    return sessionmaker(
        bind=_engine_for_url(database_url),
        autoflush=False,
        expire_on_commit=False,
    )


def get_engine() -> Engine:
    return _engine_for_url(get_settings().database_url)


def get_db() -> Generator[Session, None, None]:
    factory = _session_factory_for_url(get_settings().database_url)
    with factory() as session:
        yield session
