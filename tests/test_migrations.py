from pathlib import Path

from alembic.autogenerate import compare_metadata
from alembic.config import Config
from alembic.migration import MigrationContext
from sqlalchemy import create_engine, inspect, text

from alembic import command
from app.core.config import get_settings
from app.db.base import Base
from app.models import Task, User  # noqa: F401

PROJECT_ROOT = Path(__file__).resolve().parents[1]


def test_initial_migration_creates_schema(tmp_path, monkeypatch):
    database_path = tmp_path / "migration.db"
    database_url = f"sqlite:///{database_path.as_posix()}"
    monkeypatch.setenv("DATABASE_URL", database_url)
    monkeypatch.setenv("JWT_SECRET_KEY", "migration-test-secret-key-long-enough-12345")
    monkeypatch.setenv("JWT_ISSUER", "task-api-test")
    get_settings.cache_clear()

    config = Config(str(PROJECT_ROOT / "alembic.ini"))
    config.set_main_option("script_location", str(PROJECT_ROOT / "alembic"))
    config.set_main_option("prepend_sys_path", str(PROJECT_ROOT))
    command.upgrade(config, "head")

    engine = create_engine(database_url)
    with engine.connect() as connection:
        tables = set(inspect(connection).get_table_names())
        differences = compare_metadata(MigrationContext.configure(connection), Base.metadata)
    assert {"users", "tasks", "alembic_version"}.issubset(tables)
    assert differences == []

    command.downgrade(config, "base")
    with engine.connect() as connection:
        tables_after_downgrade = set(inspect(connection).get_table_names())
        current_revision = connection.execute(
            text("SELECT version_num FROM alembic_version")
        ).scalar_one_or_none()
    engine.dispose()
    get_settings.cache_clear()

    assert not {"users", "tasks"}.intersection(tables_after_downgrade)
    assert current_revision is None
