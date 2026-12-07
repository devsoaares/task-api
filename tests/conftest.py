import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import sessionmaker

from app.core.config import get_settings
from app.db.base import Base
from app.db.session import build_engine, get_db
from app.main import create_app
from app.models import Task, User  # noqa: F401


@pytest.fixture
def client(tmp_path, monkeypatch) -> TestClient:
    database_url = f"sqlite:///{(tmp_path / 'test.db').as_posix()}"
    monkeypatch.setenv("DATABASE_URL", database_url)
    monkeypatch.setenv("JWT_SECRET_KEY", "test-only-secret-key-which-is-long-enough-12345")
    monkeypatch.setenv("JWT_ISSUER", "task-api-test")
    get_settings.cache_clear()

    engine = build_engine(database_url)
    Base.metadata.create_all(engine)
    session_factory = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)

    def override_get_db():
        with session_factory() as session:
            yield session

    application = create_app()
    application.dependency_overrides[get_db] = override_get_db

    with TestClient(application) as test_client:
        yield test_client

    application.dependency_overrides.clear()
    engine.dispose()
    get_settings.cache_clear()
