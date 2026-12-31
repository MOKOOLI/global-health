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
    "ON_ERROR_STOP", "No database is dropped", "urlparse", "actual != expected",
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


COLUMN_CONTRACTS = [
    ("country", "iso3"), ("country", "name_en"), ("country", "population_year"),
    ("disease", "slug"), ("disease", "icd10"), ("disease", "icd11"),
    ("source", "code"), ("source", "license"), ("source", "is_synthetic"),
    ("indicator", "code"), ("indicator", "unit"), ("indicator", "age_standardized"),
    ("observation", "country_iso3"), ("observation", "indicator_id"), ("observation", "year"),
    ("observation", "value"), ("observation", "low"), ("observation", "high"),
    ("observation", "data_quality"), ("observation", "retrieved_at"),
    ("surveillance_series", "metric"), ("surveillance_series", "unit"),
    ("surveillance_weekly", "week_start"), ("surveillance_weekly", "value"),
    ("api_key", "key_hash"), ("api_key", "revoked"),
    ("resilience_event", "event_type"), ("resilience_event", "created_at"),
]


@pytest.mark.parametrize("table,column", COLUMN_CONTRACTS)
def test_baseline_preserves_critical_schema_columns(tmp_path, table, column):
    database = tmp_path / f"columns-{table}-{column}.db"
    command.upgrade(_alembic_config(f"sqlite:///{database}"), "head")
    engine = create_engine(f"sqlite:///{database}")
    try:
        assert column in {item["name"] for item in inspect(engine).get_columns(table)}
    finally:
        engine.dispose()


@pytest.mark.parametrize("table,expected_columns", [
    ("observation", {"country_iso3", "indicator_id", "year", "sex", "age_group"}),
    ("surveillance_series", {"disease_id", "country_iso3", "source_id", "metric"}),
    ("surveillance_weekly", {"series_id", "week_start"}),
])
def test_baseline_preserves_idempotent_observation_unique_keys(tmp_path, table, expected_columns):
    database = tmp_path / f"unique-{table}.db"
    command.upgrade(_alembic_config(f"sqlite:///{database}"), "head")
    engine = create_engine(f"sqlite:///{database}")
    try:
        constraints = inspect(engine).get_unique_constraints(table)
        assert any(set(item.get("column_names") or []) == expected_columns for item in constraints)
    finally:
        engine.dispose()


@pytest.mark.parametrize("table,column,target_table,target_column", [
    ("observation", "country_iso3", "country", "iso3"),
    ("observation", "indicator_id", "indicator", "id"),
    ("surveillance_weekly", "series_id", "surveillance_series", "id"),
    ("surveillance_series", "country_iso3", "country", "iso3"),
    ("surveillance_series", "disease_id", "disease", "id"),
])
def test_baseline_preserves_critical_foreign_keys(tmp_path, table, column, target_table, target_column):
    database = tmp_path / f"fk-{table}-{column}.db"
    command.upgrade(_alembic_config(f"sqlite:///{database}"), "head")
    engine = create_engine(f"sqlite:///{database}")
    try:
        foreign_keys = inspect(engine).get_foreign_keys(table)
        assert any(
            item.get("constrained_columns") == [column]
            and item.get("referred_table") == target_table
            and item.get("referred_columns") == [target_column]
            for item in foreign_keys
        )
    finally:
        engine.dispose()


def test_migration_cli_upgrade_current_and_check_on_disposable_sqlite(tmp_path):
    database = tmp_path / "cli-migration.db"
    import os

    env = dict(os.environ)
    env["DATABASE_URL"] = f"sqlite:///{database}"
    for args in (
        ["db-upgrade"],
        ["db-current"],
        ["db-check"],
    ):
        result = subprocess.run(
            ["python", "-m", "etl.run", *args],
            cwd=BACKEND, env=env, capture_output=True, text=True,
        )
        assert result.returncode == 0, result.stdout + result.stderr


def test_migration_cli_history_does_not_need_database(tmp_path):
    import os

    env = dict(os.environ)
    env["DATABASE_URL"] = f"sqlite:///{tmp_path / 'unused.db'}"
    result = subprocess.run(
        ["python", "-m", "etl.run", "db-history"],
        cwd=BACKEND, env=env, capture_output=True, text=True,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert "0001_baseline" in result.stdout + result.stderr
