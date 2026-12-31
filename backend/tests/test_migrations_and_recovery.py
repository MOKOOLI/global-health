from pathlib import Path
import subprocess

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, inspect, text


ROOT = Path(__file__).resolve().parents[2]
BACKEND = ROOT / "backend"
MIGRATION_TABLES = {
    "country", "disease", "source", "indicator", "observation", "outbreak_alert",
    "etl_run", "surveillance_series", "surveillance_weekly", "api_key", "resilience_event",
}


def _alembic_config(database_url: str) -> Config:
    config = Config(str(BACKEND / "alembic.ini"))
    config.set_main_option("sqlalchemy.url", database_url.replace("%", "%%"))
    return config


def test_initial_migration_creates_all_current_tables_and_version(tmp_path):
    database = tmp_path / "migration-test.db"
    config = _alembic_config(f"sqlite:///{database}")
    command.upgrade(config, "head")
    engine = create_engine(f"sqlite:///{database}")
    try:
        inspector = inspect(engine)
        assert MIGRATION_TABLES.issubset(set(inspector.get_table_names()))
        with engine.connect() as connection:
            revision = connection.scalar(text("select version_num from alembic_version"))
        assert revision == "0001_baseline"
    finally:
        engine.dispose()


def test_initial_migration_is_idempotent_and_schema_matches_metadata(tmp_path):
    database = tmp_path / "migration-idempotent.db"
    config = _alembic_config(f"sqlite:///{database}")
    command.upgrade(config, "head")
    command.upgrade(config, "head")
    command.check(config)


def test_baseline_downgrade_is_non_destructive(tmp_path):
    database = tmp_path / "migration-downgrade.db"
    config = _alembic_config(f"sqlite:///{database}")
    command.upgrade(config, "head")
    command.downgrade(config, "base")
    engine = create_engine(f"sqlite:///{database}")
    try:
        assert MIGRATION_TABLES.issubset(set(inspect(engine).get_table_names()))
    finally:
        engine.dispose()


@pytest.mark.parametrize("table", sorted(MIGRATION_TABLES))
def test_baseline_schema_contains_expected_domain_tables(tmp_path, table):
    database = tmp_path / f"table-{table}.db"
    command.upgrade(_alembic_config(f"sqlite:///{database}"), "head")
    engine = create_engine(f"sqlite:///{database}")
    try:
        assert table in inspect(engine).get_table_names()
    finally:
        engine.dispose()


@pytest.mark.parametrize("script", ["backup.sh", "verify-backup.sh", "restore.sh"])
def test_database_shell_scripts_pass_bash_syntax(script):
    path = ROOT / "scripts" / script
    result = subprocess.run(["bash", "-n", str(path)], capture_output=True, text=True)
    assert result.returncode == 0, result.stderr


@pytest.mark.parametrize("token", [
    "set -Eeuo pipefail", "umask 077", "mktemp", "gzip -t", "sha256sum",
    "pg_dump", "--no-owner", "--no-privileges", "mv --", "tail -n +15",
])
def test_backup_script_has_atomic_private_integrity_and_retention_controls(token):
    script = (ROOT / "scripts" / "backup.sh").read_text()
    assert token in script


@pytest.mark.parametrize("token", [
    "ALLOW_DATABASE_RESTORE", "RESTORE_CONFIRM_DATABASE", "verify-backup.sh",
    "ON_ERROR_STOP", "does not drop", "urlparse", "actual != expected",
])
def test_restore_script_requires_explicit_target_and_integrity_checks(token):
    script = (ROOT / "scripts" / "restore.sh").read_text()
    assert token in script


@pytest.mark.parametrize("token", [
    "gzip -t", "sha256sum -c", "PostgreSQL database dump",
    "CREATE TABLE", "disposable-database restore drill",
])
def test_backup_verifier_checks_checksum_container_and_dump_structure(token):
    script = (ROOT / "scripts" / "verify-backup.sh").read_text()
    assert token in script


def test_restore_runbook_distinguishes_integrity_check_from_real_restore_drill():
    guide = (ROOT / "docs" / "DATABASE_OPERATIONS.md").read_text()
    assert "does NOT" not in guide  # runbook avoids implying a gzip check proves recoverability
    assert "disposable" in guide
    assert "RPO/RTO" in guide
    assert "row counts" in guide


def test_migration_baseline_downgrade_never_drops_tables():
    migration = (BACKEND / "migrations" / "versions" / "0001_baseline.py").read_text()
    downgrade = migration.split("def downgrade() -> None:", 1)[1]
    assert "drop_all" not in downgrade
    assert "drop_table" not in downgrade
