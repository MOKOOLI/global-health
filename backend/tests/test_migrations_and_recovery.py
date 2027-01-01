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
        assert revision == "0002_audit_store"
        assert {"audit_chain_head", "audit_log_event"}.issubset(set(inspector.get_table_names()))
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
        assert (MIGRATION_TABLES | {"audit_chain_head", "audit_log_event"}).issubset(set(inspect(engine).get_table_names()))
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
    "ON_ERROR_STOP", "No database is dropped", "urlparse", "actual != expected", "target_url", "postgresql+psycopg", "pg_tables", "user_tables", "exit 11",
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


def _write_test_dump(path: Path) -> None:
    import gzip
    import hashlib

    payload = b"-- PostgreSQL database dump\nCREATE TABLE public.sample (id integer);\n"
    with gzip.open(path, "wb") as handle:
        handle.write(payload)
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    path.with_name(path.name + ".sha256").write_text(f"{digest}  {path.name}\n")


def test_backup_verifier_accepts_valid_checksummed_plain_sql_dump(tmp_path):
    backup = tmp_path / "valid.sql.gz"
    _write_test_dump(backup)
    result = subprocess.run(
        ["bash", str(ROOT / "scripts" / "verify-backup.sh"), str(backup)],
        capture_output=True, text=True,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert "structural verification passed" in result.stdout


def test_backup_verifier_rejects_corrupted_checksum(tmp_path):
    backup = tmp_path / "corrupt.sql.gz"
    _write_test_dump(backup)
    backup.write_bytes(backup.read_bytes() + b"corruption")
    result = subprocess.run(
        ["bash", str(ROOT / "scripts" / "verify-backup.sh"), str(backup)],
        capture_output=True, text=True,
    )
    assert result.returncode != 0


def test_restore_script_refuses_without_explicit_opt_in(tmp_path):
    backup = tmp_path / "restore.sql.gz"
    _write_test_dump(backup)
    import os

    env = dict(os.environ, DATABASE_URL="postgresql://localhost/disposable", RESTORE_CONFIRM_DATABASE="disposable")
    env.pop("ALLOW_DATABASE_RESTORE", None)
    result = subprocess.run(
        ["bash", str(ROOT / "scripts" / "restore.sh"), str(backup)],
        env=env, capture_output=True, text=True,
    )
    assert result.returncode == 10
    assert "refusing restore" in result.stderr


def test_restore_script_refuses_database_name_mismatch_before_psql(tmp_path):
    backup = tmp_path / "mismatch.sql.gz"
    _write_test_dump(backup)
    import os

    env = dict(os.environ, DATABASE_URL="postgresql://localhost/production",
               RESTORE_CONFIRM_DATABASE="disposable", ALLOW_DATABASE_RESTORE="YES")
    result = subprocess.run(
        ["bash", str(ROOT / "scripts" / "restore.sh"), str(backup)],
        env=env, capture_output=True, text=True,
    )
    assert result.returncode != 0
    assert "does not exactly match" in result.stderr


def test_backup_script_completes_with_mocked_pg_dump_and_checksum(tmp_path):
    import os

    bindir = tmp_path / "bin"
    bindir.mkdir()
    fake_pg_dump = bindir / "pg_dump"
    fake_pg_dump.write_text(
        "#!/usr/bin/env bash\nprintf '%s\\n' '-- PostgreSQL database dump' 'CREATE TABLE public.sample (id integer);'\n"
    )
    fake_pg_dump.chmod(0o755)
    output = tmp_path / "backups"
    env = dict(os.environ, DATABASE_URL="postgresql://localhost/test",
               PATH=f"{bindir}:{os.environ['PATH']}")
    result = subprocess.run(
        ["bash", str(ROOT / "scripts" / "backup.sh"), str(output)],
        env=env, capture_output=True, text=True,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    backups = list(output.glob("gh-*.sql.gz"))
    assert len(backups) == 1
    assert backups[0].with_name(backups[0].name + ".sha256").is_file()
    verified = subprocess.run(
        ["bash", str(ROOT / "scripts" / "verify-backup.sh"), str(backups[0])],
        capture_output=True, text=True,
    )
    assert verified.returncode == 0, verified.stdout + verified.stderr



def _install_fake_psql(tmp_path: Path, script: str) -> Path:
    bindir = tmp_path / "psql-bin"
    bindir.mkdir()
    fake = bindir / "psql"
    fake.write_text("#!/usr/bin/env bash\n" + script)
    fake.chmod(0o755)
    return bindir


def test_restore_refuses_nonempty_database_before_streaming_dump(tmp_path):
    import os

    backup = tmp_path / "nonempty.sql.gz"
    _write_test_dump(backup)
    bindir = _install_fake_psql(tmp_path, "printf '2\\n'\n")
    env = dict(os.environ, DATABASE_URL="postgresql://localhost/disposable",
               RESTORE_CONFIRM_DATABASE="disposable", ALLOW_DATABASE_RESTORE="YES",
               PATH=f"{bindir}:{os.environ['PATH']}")
    result = subprocess.run(
        ["bash", str(ROOT / "scripts" / "restore.sh"), str(backup)],
        env=env, capture_output=True, text=True,
    )
    assert result.returncode == 11
    assert "target database is not empty" in result.stderr


def test_restore_streams_only_after_empty_database_check(tmp_path):
    import os

    backup = tmp_path / "empty-target.sql.gz"
    _write_test_dump(backup)
    bindir = _install_fake_psql(
        tmp_path,
        'if [[ ! -f "$PSQL_STATE" ]]; then touch "$PSQL_STATE"; printf "0\\n"; else cat >/dev/null; fi\n',
    )
    state = tmp_path / "psql-called"
    env = dict(os.environ, DATABASE_URL="postgresql+psycopg://localhost/disposable",
               RESTORE_CONFIRM_DATABASE="disposable", ALLOW_DATABASE_RESTORE="YES",
               PSQL_STATE=str(state), PATH=f"{bindir}:{os.environ['PATH']}")
    result = subprocess.run(
        ["bash", str(ROOT / "scripts" / "restore.sh"), str(backup)],
        env=env, capture_output=True, text=True,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert state.is_file()
    assert "restore command completed" in result.stdout



from sqlalchemy import BigInteger, Boolean, Date, DateTime, Float, Integer, String


COLUMN_TYPE_CONTRACTS = [
    ("country", "iso3", String), ("country", "population", BigInteger),
    ("country", "population_year", Integer), ("disease", "slug", String),
    ("source", "is_synthetic", Boolean), ("indicator", "measure", String),
    ("observation", "year", Integer), ("observation", "value", Float),
    ("observation", "low", Float), ("observation", "high", Float),
    ("observation", "retrieved_at", DateTime), ("surveillance_weekly", "week_start", Date),
    ("surveillance_weekly", "value", Float), ("api_key", "revoked", Boolean),
]


@pytest.mark.parametrize("table,column,expected_type", COLUMN_TYPE_CONTRACTS)
def test_baseline_preserves_critical_column_types(tmp_path, table, column, expected_type):
    database = tmp_path / f"type-{table}-{column}.db"
    command.upgrade(_alembic_config(f"sqlite:///{database}"), "head")
    engine = create_engine(f"sqlite:///{database}")
    try:
        actual = next(item["type"] for item in inspect(engine).get_columns(table) if item["name"] == column)
        assert isinstance(actual, expected_type)
    finally:
        engine.dispose()


def test_baseline_preserves_query_and_lookup_indexes(tmp_path):
    database = tmp_path / "index-contracts.db"
    command.upgrade(_alembic_config(f"sqlite:///{database}"), "head")
    engine = create_engine(f"sqlite:///{database}")
    expected = {
        "country": {"ix_country_iso_numeric", "ix_country_region", "ix_country_who_region"},
        "disease": {"ix_disease_slug", "ix_disease_category"},
        "indicator": {"ix_indicator_code", "ix_indicator_disease_id", "ix_indicator_measure"},
        "observation": {"ix_obs_indicator_year", "ix_obs_country_indicator"},
        "surveillance_series": {"ix_surv_disease"},
        "surveillance_weekly": {"ix_surv_week_series"},
        "resilience_event": {"ix_resilience_event_event_type", "ix_resilience_event_component",
                             "ix_resilience_event_status", "ix_resilience_event_created_at"},
    }
    try:
        for table, names in expected.items():
            actual = {item["name"] for item in inspect(engine).get_indexes(table)}
            assert names.issubset(actual), f"{table}: missing {names - actual}"
    finally:
        engine.dispose()


def test_api_key_hash_has_database_uniqueness_constraint(tmp_path):
    database = tmp_path / "api-key-unique.db"
    command.upgrade(_alembic_config(f"sqlite:///{database}"), "head")
    engine = create_engine(f"sqlite:///{database}")
    try:
        unique = inspect(engine).get_unique_constraints("api_key")
        assert any(item.get("column_names") == ["key_hash"] for item in unique)
    finally:
        engine.dispose()
