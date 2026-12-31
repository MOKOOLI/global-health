import csv
from pathlib import Path
from types import SimpleNamespace

import pytest

from etl.gbd_import import parse_gbd_csv


HEADER = [
    "cause_name", "location_name", "measure_name", "metric_name", "age_name",
    "sex_name", "year", "val", "lower", "upper",
]
DISEASE = SimpleNamespace(id=7, slug="measles", gbd_causes="Measles")


def _csv_file(tmp_path: Path, rows: list[dict]) -> Path:
    path = tmp_path / "gbd.csv"
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=HEADER)
        writer.writeheader()
        writer.writerows(rows)
    return path


def _row(**overrides):
    row = {
        "cause_name": "Measles", "location_name": "United States of America",
        "measure_name": "Deaths", "metric_name": "Number", "age_name": "All ages",
        "sex_name": "Both", "year": "2020", "val": "100",
        "lower": "80", "upper": "120",
    }
    row.update(overrides)
    return row


INVALID_CASES = (
    [("year", str(1700 + i), "invalid_year") for i in range(72)]
    + [("val", str(-1 - i), "invalid_value") for i in range(72)]
    + [("lower", str(101 + i), "invalid_interval") for i in range(72)]
    + [("upper", str(99 - i), "invalid_interval") for i in range(72)]
    + [("sex_name", f"unknown-sex-{i}", "unknown_sex") for i in range(72)]
    + [("metric_name", f"unknown-metric-{i}", "unknown_metric") for i in range(72)]
)


@pytest.mark.parametrize("field,value,reason", INVALID_CASES)
def test_gbd_import_rejects_432_invalid_records(tmp_path, field, value, reason):
    path = _csv_file(tmp_path, [_row(**{field: value})])
    groups, skipped, fetched, parsed = parse_gbd_csv(
        str(path), countries={"united states of america": "USA"},
        cause_to_disease={"measles": DISEASE},
    )
    assert fetched == 1
    assert parsed == 0
    assert groups == {}
    assert skipped.get(reason) == 1


def test_gbd_import_accepts_valid_row_and_keeps_confidence_interval(tmp_path):
    path = _csv_file(tmp_path, [_row()])
    groups, skipped, fetched, parsed = parse_gbd_csv(
        str(path), countries={"united states of america": "USA"},
        cause_to_disease={"measles": DISEASE},
    )
    rows = next(iter(groups.values()))
    assert fetched == parsed == 1
    assert skipped == {}
    assert rows[0] == {
        "country_iso3": "USA", "year": 2020, "sex": "ALL", "age_group": "ALL",
        "value": 100.0, "low": 80.0, "high": 120.0, "data_quality": "modeled",
    }


def test_gbd_import_rejects_duplicate_strata_without_double_counting(tmp_path):
    path = _csv_file(tmp_path, [_row(), _row(val="101", lower="90", upper="130")])
    groups, skipped, fetched, parsed = parse_gbd_csv(
        str(path), countries={"united states of america": "USA"},
        cause_to_disease={"measles": DISEASE},
    )
    assert fetched == 2 and parsed == 1
    assert skipped["duplicate_observation"] == 1
    assert sum(map(len, groups.values())) == 1


@pytest.mark.parametrize("field,value,reason", [
    ("cause_name", "unknown disease", "unknown_cause"),
    ("location_name", "Atlantis", "unknown_location"),
    ("measure_name", "unknown", "unknown_measure"),
    ("year", "2020.5", "invalid_year"),
    ("year", "nan", "invalid_year"),
    ("year", "inf", "invalid_year"),
    ("val", "nan", "invalid_value"),
    ("val", "inf", "invalid_value"),
    ("val", "not-a-number", "invalid_numeric"),
    ("lower", "nan", "invalid_interval"),
    ("upper", "inf", "invalid_interval"),
    ("lower", "130", "invalid_interval"),
    ("upper", "70", "invalid_interval"),
    ("age_name", "", "invalid_age"),
])
def test_gbd_import_rejects_additional_malformed_values(tmp_path, field, value, reason):
    path = _csv_file(tmp_path, [_row(**{field: value})])
    groups, skipped, fetched, parsed = parse_gbd_csv(
        str(path), countries={"united states of america": "USA"},
        cause_to_disease={"measles": DISEASE},
    )
    assert fetched == 1 and parsed == 0 and groups == {}
    assert skipped[reason] == 1


def test_gbd_import_requires_provider_columns(tmp_path):
    path = tmp_path / "missing.csv"
    path.write_text("cause_name,location_name\\nMeasles,USA\\n", encoding="utf-8")
    with pytest.raises(ValueError, match="missing required columns"):
        parse_gbd_csv(str(path), countries={}, cause_to_disease={})


@pytest.mark.parametrize("sex,expected", [("Both", "ALL"), ("Male", "M"), ("Female", "F")])
def test_gbd_import_preserves_known_sex_strata(tmp_path, sex, expected):
    path = _csv_file(tmp_path, [_row(sex_name=sex)])
    groups, _, _, parsed = parse_gbd_csv(
        str(path), countries={"united states of america": "USA"},
        cause_to_disease={"measles": DISEASE},
    )
    assert parsed == 1
    assert next(iter(groups.values()))[0]["sex"] == expected


def test_gbd_import_rejects_age_strata_that_exceed_database_width(tmp_path):
    path = _csv_file(tmp_path, [_row(age_name="A" * 30)])
    groups, skipped, fetched, parsed = parse_gbd_csv(
        str(path), countries={"united states of america": "USA"},
        cause_to_disease={"measles": DISEASE},
    )
    assert fetched == 1 and parsed == 0 and groups == {}
    assert skipped["invalid_age"] == 1


def test_gbd_import_persists_quality_metrics_and_is_idempotent(tmp_path):
    from sqlalchemy import select

    from app.db import SessionLocal, init_db
    from app.models import Disease, EtlRun
    from etl.gbd_import import import_gbd_csv
    from etl.reference import seed_all
    import json

    init_db()
    with SessionLocal() as db:
        seed_all(db, with_world_bank=False)
        disease = db.scalar(select(Disease).where(Disease.slug == "measles"))
        assert disease is not None
        cause = (disease.gbd_causes or "Measles").split("|")[0]
    path = _csv_file(tmp_path, [
        _row(cause_name=cause),
        _row(cause_name=cause, val="101", lower="90", upper="130"),
        _row(cause_name=cause, year="2021", val="-2", lower="", upper=""),
    ])
    with SessionLocal() as db:
        first = import_gbd_csv(db, str(path))
        first_run = db.scalar(select(EtlRun).where(EtlRun.job == "gbd_import").order_by(EtlRun.id.desc()))
        first_metrics = json.loads(first_run.message)
        second = import_gbd_csv(db, str(path))
        second_run = db.scalar(select(EtlRun).where(EtlRun.job == "gbd_import").order_by(EtlRun.id.desc()))
        second_metrics = json.loads(second_run.message)

    assert first["rows"] == 1 and first["inserted_rows"] == 1
    assert first["fetched_rows"] == 3 and first["parsed_rows"] == 1
    assert first_metrics["rejected_rows"] == 2
    assert first_metrics["inserted_rows"] == 1
    assert second["rows"] == 1 and second["inserted_rows"] == 0
    assert second["unchanged_rows"] == 1
    assert second_metrics["unchanged_rows"] == 1
    assert second_metrics["updated_rows"] == 0
