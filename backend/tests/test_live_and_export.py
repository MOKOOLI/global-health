import json
import os
import tempfile
from datetime import date, timedelta

os.environ.setdefault("DATABASE_URL", f"sqlite:///{tempfile.mkdtemp()}/live.db")

import numpy as np  # noqa: E402
import pytest  # noqa: E402
from sqlalchemy import select  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app import apikeys  # noqa: E402
from app.db import SessionLocal, init_db  # noqa: E402
from app.models import (EtlRun, Observation, Indicator, Source, SurveillanceSeries, SurveillanceWeekly)  # noqa: E402
from etl.common import Run, get_or_create_source, upsert_indicator, upsert_observations  # noqa: E402
from app.main import app, limiter  # noqa: E402
from app.routes_extra import _surveillance_source_code  # noqa: E402
from etl import live  # noqa: E402
from etl import surveillance as S  # noqa: E402
from etl.reference import seed_all  # noqa: E402

START = date(2022, 1, 3)


@pytest.fixture(scope="module")
def client():
    init_db()
    rng = np.random.default_rng(5)
    with SessionLocal() as db:
        seed_all(db, with_world_bank=False)
        data = {}
        for iso in ("BRA", "IND", "FRA", "KEN", "JPN"):
            y = rng.poisson(30, 80).astype(float)
            if iso in ("BRA", "IND"):
                y[-6:] = (y[-6:] * np.exp(0.5 * np.arange(1, 7))).round()
            data[iso] = {START + timedelta(days=7 * i): float(v) for i, v in enumerate(y)}
        S.write_weekly(db, "mpox", "TEST", data)
    limiter.hits.clear()
    with TestClient(app) as c:
        yield c


def test_frames_shape(client):
    limiter.hits.clear()
    f = client.get("/api/surveillance/mpox/frames?step=4").json()
    assert len(f["weeks"]) == len(f["codes"]) == len(f["levels"]) and len(f["codes"][0]) == len(f["countries"])
    assert f["weeks"][-1] == max(f["weeks"]) and f["phase_codes"][5] == "epidemic"
    last = dict(zip(f["countries"], f["codes"][-1]))
    assert last["BRA"] in (4, 5) and all(0 <= c < 7 for c in f["codes"][-1])
    assert len(f["numeric"]) == len(f["countries"]) == len(f["names"])


def test_csv_export_and_cite(client):
    limiter.hits.clear()
    r = client.get("/api/export/surveillance/mpox/BRA.csv")
    assert r.status_code == 200 and r.text.startswith("﻿iso3,week_start") and r.text.count("\n") > 70
    assert client.get("/api/export/surveillance/mpox/ZZZ.csv").status_code == 404
    assert client.get("/api/export/indicator/nope.csv").status_code == 404
    c = client.get("/api/cite?kind=surveillance&key=mpox").json()
    assert "Global Health Atlas" in c["apa"] and c["bibtex"].startswith("@misc{")
    assert client.get("/api/cite?kind=zzz&key=x").status_code == 422


def test_live_isolates_failures_and_reports_health(client, tmp_path, monkeypatch):
    feeds = tmp_path / "f.json"
    feeds.write_text(json.dumps([
        {"name": "bad", "kind": "owid-mpox", "source": "/definitely/not/here.csv"},
        {"name": "off", "kind": "cdc-nndss", "enabled": False, "hint": "fill me"},
        {"name": "good", "kind": "csv", "source": str(tmp_path / "g.csv"), "disease": "mpox",
         "date_col": "d", "value_col": "v", "country_col": "c"},
    ]))
    (tmp_path / "g.csv").write_text("d,c,v\n" + "\n".join(
        f"{(START + timedelta(days=7 * i)).isoformat()},FRA,{5 + i}" for i in range(12)) + "\n")
    monkeypatch.setattr(live.time, "sleep", lambda s: None)
    with SessionLocal() as db:
        rep = live.run_live(db, feeds_path=feeds, retries=1)
    assert rep["bad"]["status"] == "failed" and rep["good"]["status"] == "ok" and rep["off"]["status"] == "disabled"
    limiter.hits.clear()
    jobs = {j["job"]: j for j in client.get("/api/health/sources").json()["jobs"]}
    assert jobs["live:bad"]["last_status"] == "failed" and jobs["live:bad"]["last_failure_message"]
    assert jobs["live:bad"]["freshness_state"] == "failed"
    assert jobs["live:bad"]["feed_class"] == "surveillance"
    assert jobs["live:bad"]["expected_interval_hours"] == 240
    assert jobs["surv_csv"]["latest_observation_date"] is not None
    assert jobs["surv_csv"]["data_freshness_state"] == "stale"
    assert jobs["surv_csv"]["observation_age_days"] > 365



def test_surveillance_job_source_mapping():
    assert _surveillance_source_code("surv_jhu_covid") == "JHU_CSSE"
    assert _surveillance_source_code("surv_owid_mpox") == "OWID_MPOX"
    assert _surveillance_source_code("surv_who_covid") == "WHO_COVID"
    assert _surveillance_source_code("surv_delphi_fluview") == "CDC_FLUVIEW"
    assert _surveillance_source_code("surv_unknown") is None



def test_feed_manifest_validation_rejects_duplicate_names():
    with pytest.raises(ValueError, match="duplicate feed name"):
        live.validate_feeds([
            {"name": "same", "kind": "who-gho"},
            {"name": "same", "kind": "who-don"},
        ])


def test_feed_manifest_validation_rejects_enabled_nndss_placeholders():
    with pytest.raises(ValueError, match="FILL_ME"):
        live.validate_feeds([
            {"name": "measles", "kind": "cdc-nndss", "enabled": True,
             "disease": "measles", "label": "FILL_ME", "geo": ["FILL_ME"]}
        ])


def test_feed_manifest_validation_allows_disabled_nndss_template():
    result = live.validate_feeds([
        {"name": "measles", "kind": "cdc-nndss", "enabled": False,
         "disease": "measles", "label": "FILL_ME", "geo": ["FILL_ME"]}
    ])
    assert result[0]["enabled"] is False


def test_feed_manifest_validation_rejects_unknown_kind_and_bad_country_kind():
    with pytest.raises(ValueError, match="unsupported"):
        live.validate_feeds([{"name": "unknown", "kind": "mystery"}])
    with pytest.raises(ValueError, match="country_kind"):
        live.validate_feeds([
            {"name": "custom", "kind": "csv", "source": "fixture.csv", "disease": "mpox",
             "date_col": "date", "value_col": "count", "country_col": "country",
             "country_kind": "planet"}
        ])


def test_feed_manifest_validation_rejects_non_boolean_enabled():
    with pytest.raises(ValueError, match="enabled must be a boolean"):
        live.validate_feeds([{"name": "who", "kind": "who-gho", "enabled": "yes"}])


def test_feed_manifest_validation_normalizes_feed_names():
    result = live.validate_feeds([{"name": "  who-gho  ", "kind": "who-gho"}])
    assert result[0]["name"] == "who-gho"



def test_live_zero_write_is_not_mislabeled_as_empty_source(tmp_path, monkeypatch):
    manifest = tmp_path / "zero.json"
    manifest.write_text(json.dumps([
        {"name": "zero", "kind": "who-gho"}
    ]))
    monkeypatch.setattr(live, "_dispatch", lambda db, feed: {"rows": 0})
    with SessionLocal() as db:
        report = live.run_live(db, feeds_path=manifest, retries=0)
    assert report["zero"]["status"] == "ok"
    assert report["zero"]["yield_state"] == "no_new_rows_written"
    assert "unchanged or unmatched" in report["zero"]["yield_note"]
    assert report["zero"]["attempts"] == 1
    assert report["zero"]["duration_ms"] >= 0


def test_live_retry_attempts_are_reported(tmp_path, monkeypatch):
    manifest = tmp_path / "retry.json"
    manifest.write_text(json.dumps([{"name": "retry", "kind": "who-gho"}]))
    calls = {"n": 0}

    def dispatch(db, feed):
        calls["n"] += 1
        if calls["n"] == 1:
            raise RuntimeError("temporary network timeout")
        return {"rows": 3, "inserted_rows": 3, "updated_rows": 0}

    monkeypatch.setattr(live, "_dispatch", dispatch)
    monkeypatch.setattr(live.time, "sleep", lambda _: None)
    with SessionLocal() as db:
        report = live.run_live(db, feeds_path=manifest, retries=1)
    assert report["retry"]["status"] == "ok"
    assert report["retry"]["attempts"] == 2
    assert report["retry"]["yield_state"] == "new_rows_inserted"


def test_run_persists_versioned_success_metrics_and_duration():
    with SessionLocal() as db:
        with Run(db, "test:structured-success") as run:
            run.rows = 4
            run.record(parsed_rows=4, inserted_rows=3, updated_rows=1,
                       source_observed_at="2026-12-28")
        record = db.scalar(select(EtlRun).where(EtlRun.job == "test:structured-success")
                           .order_by(EtlRun.id.desc()))
        metrics = json.loads(record.message)
    assert record.status == "ok" and record.rows_written == 4
    assert metrics["schema_version"] == 1
    assert metrics["parsed_rows"] == 4
    assert metrics["inserted_rows"] == 3 and metrics["updated_rows"] == 1
    assert metrics["source_observed_at"] == "2026-12-28"
    assert metrics["duration_ms"] >= 0
    assert metrics["failure_category"] is None


@pytest.mark.parametrize("message,category", [
    ("network timeout from upstream", "transport"),
    ("database integrity constraint failed", "database"),
    ("unexpected CSV column schema", "schema_or_parse"),
    ("unexpected parser format", "schema_or_parse"),
    ("transformation failed unexpectedly", "processing"),
    ("runtime exception", "processing"),
])
def test_run_classifies_failed_execution(message, category):
    with SessionLocal() as db:
        try:
            with Run(db, "test:structured-failure") as run:
                run.record(attempts=3)
                raise RuntimeError(message)
        except RuntimeError:
            pass
        record = db.scalar(select(EtlRun).where(EtlRun.job == "test:structured-failure")
                           .order_by(EtlRun.id.desc()))
        metrics = json.loads(record.message)
    assert record.status == "failed"
    assert metrics["failure_category"] == category
    assert metrics["error_type"] == "RuntimeError"
    assert metrics["attempts"] == 3
    assert message in metrics["error"]


def test_weekly_writer_records_insert_update_reject_and_observation_metrics():
    with SessionLocal() as db:
        first = {date(2001, 12, 3): 12.0, date(2001, 12, 10): 15.0}
        result = S.write_weekly(db, "mpox", "TEST_METRICS", {"BRA": first, "ZZZ": first},
                                job="test:weekly-metrics")
        first_run = db.scalar(select(EtlRun).where(EtlRun.job == "test:weekly-metrics")
                              .order_by(EtlRun.id.desc()))
        first_metrics = json.loads(first_run.message)
        assert result["rows"] == 2
        assert first_metrics["parsed_rows"] == 2
        assert first_metrics["inserted_rows"] == 2
        assert first_metrics["updated_rows"] == 0
        assert first_metrics["rejected_rows"] == 2
        assert first_metrics["source_observed_at"] == "2001-12-10"

        S.write_weekly(db, "mpox", "TEST_METRICS", {"BRA": first}, job="test:weekly-metrics")
        second_run = db.scalar(select(EtlRun).where(EtlRun.job == "test:weekly-metrics")
                               .order_by(EtlRun.id.desc()))
        second_metrics = json.loads(second_run.message)
        changed = {date(2001, 12, 3): 22.0, date(2001, 12, 10): 15.0}
        S.write_weekly(db, "mpox", "TEST_METRICS", {"BRA": changed}, job="test:weekly-metrics")
        third_run = db.scalar(select(EtlRun).where(EtlRun.job == "test:weekly-metrics")
                              .order_by(EtlRun.id.desc()))
        third_metrics = json.loads(third_run.message)
        source = db.scalar(select(Source).where(Source.code == "TEST_METRICS"))
        series = list(db.scalars(select(SurveillanceSeries).where(SurveillanceSeries.source_id == source.id)))
        for item in series:
            for observation in list(db.scalars(select(SurveillanceWeekly).where(SurveillanceWeekly.series_id == item.id))):
                db.delete(observation)
            db.delete(item)
        db.delete(source)
        db.commit()
    assert second_metrics["inserted_rows"] == 0
    assert second_metrics["updated_rows"] == 0
    assert second_metrics["unchanged_rows"] == 2
    assert third_metrics["inserted_rows"] == 0
    assert third_metrics["updated_rows"] == 1
    assert third_metrics["unchanged_rows"] == 1


def test_ops_etl_runs_endpoint_returns_safe_structured_metrics(client):
    limiter.hits.clear()
    response = client.get("/api/ops/etl-runs?limit=5")
    assert response.status_code == 200
    payload = response.json()
    assert payload["count"] <= 5
    for item in payload["runs"]:
        assert "job" in item and "metrics" in item
        assert "error" not in item["metrics"]
        assert "DATABASE_URL" not in json.dumps(item)


def test_ops_etl_runs_endpoint_validates_limit_and_status(client):
    limiter.hits.clear()
    assert client.get("/api/ops/etl-runs?limit=0").status_code == 422
    limiter.hits.clear()
    assert client.get("/api/ops/etl-runs?status=unknown").status_code == 422


@pytest.mark.parametrize("limit", [1, 5, 30, 100])
def test_ops_etl_runs_endpoint_accepts_documented_limits(client, limit):
    limiter.hits.clear()
    response = client.get(f"/api/ops/etl-runs?limit={limit}")
    assert response.status_code == 200
    assert len(response.json()["runs"]) <= limit



def test_observation_upsert_deduplicates_repeated_provider_keys_last_value_wins():
    with SessionLocal() as db:
        source = get_or_create_source(db, "UPSERT_DUP_TEST", name="Upsert duplicate fixture")
        indicator = upsert_indicator(
            db, "UPSERT_DUP_TEST", disease_id=None, source_id=source.id,
            measure="incidence", unit="count", name_en="Upsert duplicate fixture",
        )
        db.commit()
        rows = [
            {"country_iso3": "BRA", "year": 2024, "sex": "ALL", "age_group": "ALL",
             "value": 10.0, "data_quality": "reported"},
            {"country_iso3": "BRA", "year": 2024, "sex": "ALL", "age_group": "ALL",
             "value": 12.0, "data_quality": "reported"},
        ]
        metrics = {}
        accepted = upsert_observations(db, indicator.id, rows, metrics=metrics)
        db.commit()
        value = db.scalar(select(Observation.value).where(Observation.indicator_id == indicator.id))
        db.execute(Observation.__table__.delete().where(Observation.indicator_id == indicator.id))
        db.delete(indicator)
        db.delete(source)
        db.commit()
    assert accepted == 1
    assert metrics == {"inserted_rows": 1, "updated_rows": 0, "unchanged_rows": 0, "duplicate_rows": 1}
    assert value == 12.0


def test_observation_upsert_reports_update_on_existing_key():
    with SessionLocal() as db:
        source = get_or_create_source(db, "UPSERT_UPDATE_TEST", name="Upsert update fixture")
        indicator = upsert_indicator(
            db, "UPSERT_UPDATE_TEST", disease_id=None, source_id=source.id,
            measure="incidence", unit="count", name_en="Upsert update fixture",
        )
        db.commit()
        base = {"country_iso3": "BRA", "year": 2023, "sex": "ALL", "age_group": "ALL",
                "value": 4.0, "data_quality": "reported"}
        upsert_observations(db, indicator.id, [base])
        db.commit()
        metrics = {}
        changed = {**base, "value": 8.0}
        duplicate = {**base, "value": 9.0}
        accepted = upsert_observations(db, indicator.id, [changed, duplicate], metrics=metrics)
        db.commit()
        value = db.scalar(select(Observation.value).where(Observation.indicator_id == indicator.id))
        db.execute(Observation.__table__.delete().where(Observation.indicator_id == indicator.id))
        db.delete(indicator)
        db.delete(source)
        db.commit()
    assert accepted == 1
    assert metrics == {"inserted_rows": 0, "updated_rows": 1, "unchanged_rows": 0, "duplicate_rows": 1}
    assert value == 9.0



def test_who_loader_records_fetched_parsed_rejected_and_upsert_counts(monkeypatch):
    from etl import who_gho

    monkeypatch.setattr(who_gho, "WHO_INDICATORS", [{
        "slug": "who-telemetry-fixture", "code": "FIXTURE", "expect": ["fixture"],
        "disease": "mpox", "quality": "reported", "measure": "incidence",
        "unit": "per_100k", "name_en": "Fixture incidence",
    }])
    monkeypatch.setattr(who_gho, "official_name", lambda code: "Fixture incidence")
    monkeypatch.setattr(who_gho, "fetch_rows", lambda code: [{"raw": 1}, {"raw": 2}, {"raw": 3}])
    monkeypatch.setattr(who_gho, "parse_rows", lambda raw, quality, dim2=None: [
        {"country_iso3": "BRA", "year": 2024, "sex": "ALL", "age_group": "ALL",
         "value": 3.0, "data_quality": quality},
        {"country_iso3": "ZZZ", "year": 2024, "sex": "ALL", "age_group": "ALL",
         "value": 4.0, "data_quality": quality},
    ])
    with SessionLocal() as db:
        result = who_gho.load_who(db)
        record = db.scalar(select(EtlRun).where(EtlRun.job == "who_gho").order_by(EtlRun.id.desc()))
        metrics = json.loads(record.message)
        indicator = db.scalar(select(Indicator).where(Indicator.code == "who-telemetry-fixture"))
        db.execute(Observation.__table__.delete().where(Observation.indicator_id == indicator.id))
        db.delete(indicator)
        db.commit()
    assert result["loaded"][0]["rows"] == 1
    assert metrics["fetched_rows"] == 3
    assert metrics["parsed_rows"] == 1
    assert metrics["rejected_rows"] == 2
    assert metrics["inserted_rows"] == 1
    assert metrics["updated_rows"] == 0
    assert metrics["source_observed_at"] == "2024"



@pytest.mark.parametrize("result,expected", [
    ({"inserted_rows": 3, "updated_rows": 0}, "new_rows_inserted"),
    ({"inserted_rows": 0, "updated_rows": 2}, "existing_rows_updated"),
    ({"inserted_rows": 0, "updated_rows": 0, "unchanged_rows": 4}, "source_unchanged"),
    ({"rows": 0}, "no_new_rows_written"),
    ({"rows": 5}, "not_reported"),
])
def test_live_yield_states_require_measured_write_evidence(tmp_path, monkeypatch, result, expected):
    manifest = tmp_path / "yield.json"
    manifest.write_text(json.dumps([{"name": "yield", "kind": "who-gho"}]))
    monkeypatch.setattr(live, "_dispatch", lambda db, feed: result)
    with SessionLocal() as db:
        report = live.run_live(db, feeds_path=manifest, retries=0)
    assert report["yield"]["yield_state"] == expected


def test_run_rejects_unregistered_metric_names():
    with SessionLocal() as db:
        run = Run(db, "test:metric-contract")
        with pytest.raises(ValueError, match="unsupported ETL metric"):
            run.record(secret_token="never persist arbitrary fields")


def test_ops_etl_runs_endpoint_handles_legacy_free_text_message(client):
    with SessionLocal() as db:
        record = EtlRun(job="test:legacy-run", status="ok", rows_written=0,
                        message="legacy diagnostic that must not be returned")
        db.add(record)
        db.commit()
    limiter.hits.clear()
    response = client.get("/api/ops/etl-runs?job=test%3Alegacy-run")
    assert response.status_code == 200
    payload = response.json()["runs"]
    assert len(payload) == 1
    assert payload[0]["metrics"] == {"legacy_message_present": True}
    assert "legacy diagnostic" not in response.text
    with SessionLocal() as db:
        db.delete(db.get(EtlRun, payload[0]["id"]))
        db.commit()


def test_ops_summary_includes_only_safe_failure_classification(client):
    with SessionLocal() as db:
        record = EtlRun(
            job="test:safe-failure", status="failed", rows_written=0,
            message=json.dumps({"schema_version": 1, "failure_category": "transport",
                                "error_type": "TimeoutException", "error": "token=private"}),
        )
        db.add(record)
        db.commit()
    limiter.hits.clear()
    response = client.get("/api/ops/summary")
    assert response.status_code == 200
    failure = response.json()["latest_failure"]
    assert failure["failure_category"] == "transport"
    assert failure["error_type"] == "TimeoutException"
    assert "private" not in response.text
    with SessionLocal() as db:
        db.delete(db.scalar(select(EtlRun).where(EtlRun.job == "test:safe-failure")))
        db.commit()



@pytest.mark.parametrize("observed,expected_hours,source_code,expected_age,expected_state", [
    (date(2026, 12, 29), 240, "OWID_MPOX", 2, "fresh"),
    (date(2026, 12, 1), 240, "OWID_MPOX", 30, "stale"),
    (date(2027, 1, 2), 240, "OWID_MPOX", -2, "future_dated"),
    (None, 240, "OWID_MPOX", None, "no_observations"),
    (None, 240, None, None, "not_applicable"),
    (date(2026, 12, 20), None, "UNKNOWN", 11, "unclassified"),
])
def test_observation_freshness_policy_is_independent_and_explicit(
    observed, expected_hours, source_code, expected_age, expected_state
):
    from datetime import datetime
    from app.routes_extra import _observation_freshness

    age, state = _observation_freshness(
        observed, datetime(2026, 12, 31, 12, 0, 0), expected_hours, source_code
    )
    assert age == expected_age
    assert state == expected_state



def test_ops_etl_runs_endpoint_filters_by_job_and_status(client):
    with SessionLocal() as db:
        record = EtlRun(job="test:filter-fixture", status="failed", rows_written=0,
                        message=json.dumps({"schema_version": 1, "failure_category": "processing",
                                            "error": "must not be returned"}))
        db.add(record)
        db.commit()
        record_id = record.id
    limiter.hits.clear()
    response = client.get("/api/ops/etl-runs?job=test%3Afilter-fixture&status=failed")
    assert response.status_code == 200
    items = response.json()["runs"]
    assert len(items) == 1 and items[0]["id"] == record_id
    assert items[0]["metrics"]["failure_category"] == "processing"
    assert "must not be returned" not in response.text
    with SessionLocal() as db:
        db.delete(db.get(EtlRun, record_id))
        db.commit()


def test_ops_etl_runs_endpoint_rejects_limit_above_maximum(client):
    limiter.hits.clear()
    assert client.get("/api/ops/etl-runs?limit=101").status_code == 422


def test_ops_summary_reports_both_ingestion_and_observation_freshness(client):
    limiter.hits.clear()
    response = client.get("/api/ops/summary")
    assert response.status_code == 200
    payload = response.json()
    assert "source_freshness" in payload
    assert "observation_freshness" in payload
    assert set(payload["observation_freshness"]) == {
        "fresh", "stale", "future_dated", "no_observations", "unclassified", "not_applicable"
    }


@pytest.mark.parametrize("metric,value", [
    ("fetched_rows", 100), ("parsed_rows", 90), ("rejected_rows", 10),
    ("inserted_rows", 20), ("updated_rows", 30), ("unchanged_rows", 40),
    ("duplicate_rows", 2), ("skipped_rows", 1), ("attempts", 3),
    ("duration_ms", 123.45), ("failure_category", "transport"),
])
def test_etl_metrics_api_whitelist_preserves_supported_operational_fields(metric, value):
    from app.routes_ops import _etl_metrics

    record = EtlRun(job="test:metric-whitelist", status="ok",
                    message=json.dumps({"schema_version": 1, metric: value,
                                        "secret": "never-return", "error": "private exception"}))
    result = _etl_metrics(record)
    assert result[metric] == value
    assert "secret" not in result and "error" not in result



@pytest.mark.parametrize("field,value", [
    ("fetched_rows", -1), ("parsed_rows", -1), ("rejected_rows", -1),
    ("inserted_rows", -1), ("updated_rows", -1), ("unchanged_rows", -1), ("skipped_rows", -1),
    ("duplicate_rows", -1), ("fetched_rows", True), ("parsed_rows", 1.5),
    ("attempts", 0), ("attempts", False), ("duration_ms", -1),
    ("duration_ms", float("nan")), ("duration_ms", float("inf")),
    ("source_observed_at", 2026), ("error_type", 123),
])
def test_run_metric_contract_rejects_invalid_types_and_ranges(field, value):
    with SessionLocal() as db:
        run = Run(db, "test:metric-validation")
        with pytest.raises(ValueError):
            run.record(**{field: value})


@pytest.mark.parametrize("field,value", [
    ("fetched_rows", 0), ("parsed_rows", 12), ("rejected_rows", 0),
    ("inserted_rows", 1), ("updated_rows", 2), ("skipped_rows", 0),
    ("duplicate_rows", 0), ("attempts", 1), ("duration_ms", 0.0),
    ("source_observed_at", None), ("source_observed_at", "2026-12-30"),
    ("error_type", None), ("error_type", "ValueError"),
])
def test_run_metric_contract_accepts_valid_values(field, value):
    with SessionLocal() as db:
        run = Run(db, "test:metric-valid")
        run.record(**{field: value})
        assert run.metrics[field] == value


def test_run_metric_contract_does_not_allow_schema_version_override():
    with SessionLocal() as db:
        run = Run(db, "test:metric-version")
        with pytest.raises(ValueError, match="unsupported ETL metric"):
            run.record(schema_version=99)



def test_observation_upsert_distinguishes_unchanged_rows_from_value_updates():
    with SessionLocal() as db:
        source = get_or_create_source(db, "UPSERT_UNCHANGED_TEST", name="Upsert unchanged fixture")
        indicator = upsert_indicator(
            db, "UPSERT_UNCHANGED_TEST", disease_id=None, source_id=source.id,
            measure="incidence", unit="count", name_en="Upsert unchanged fixture",
        )
        db.commit()
        row = {"country_iso3": "BRA", "year": 2022, "sex": "ALL", "age_group": "ALL",
               "value": 7.0, "low": 5.0, "high": 9.0, "data_quality": "reported"}
        first = {}
        upsert_observations(db, indicator.id, [row], metrics=first)
        db.commit()
        second = {}
        accepted = upsert_observations(db, indicator.id, [row, row], metrics=second)
        db.commit()
        db.execute(Observation.__table__.delete().where(Observation.indicator_id == indicator.id))
        db.delete(indicator)
        db.delete(source)
        db.commit()
    assert accepted == 1
    assert first == {"inserted_rows": 1, "updated_rows": 0, "unchanged_rows": 0, "duplicate_rows": 0}
    assert second == {"inserted_rows": 0, "updated_rows": 0, "unchanged_rows": 1, "duplicate_rows": 1}



def test_annual_remote_loader_rejects_http_error_before_creating_source(monkeypatch):
    import httpx
    from etl.annual_csv import load_annual_csv

    request = httpx.Request("GET", "https://provider.example.invalid/annual.csv")
    response = httpx.Response(503, request=request)

    def fake_get(*args, **kwargs):
        return response

    monkeypatch.setattr(httpx, "get", fake_get)
    with SessionLocal() as db:
        with pytest.raises(httpx.HTTPStatusError):
            load_annual_csv(
                db, "https://provider.example.invalid/annual.csv",
                source_code="ANNUAL_HTTP_FAILURE_TEST", source_name="HTTP failure fixture",
                license="fixture", citation="fixture", disease="mpox",
                measure="incidence", unit="per_100k", indicator_code="annual-http-failure",
                name_en="Annual HTTP failure fixture", country_col="iso3",
                year_col="year", value_col="value",
            )
        assert db.scalar(select(Source).where(Source.code == "ANNUAL_HTTP_FAILURE_TEST")) is None



@pytest.mark.parametrize("diagnostic,expected_fragments", [
    ("GET https://user:pass@provider.example/data?api_key=abc123 failed", ["https://provider.example/data?[REDACTED]", "api_key=abc123"]),
    ("request failed token=supersecret password:letmein", ["token=[REDACTED]", "password:[REDACTED]"]),
    ("Authorization: Bearer abc.def.ghi", ["Bearer [REDACTED]"]),
])
def test_safe_diagnostic_redacts_credentials_and_secrets(diagnostic, expected_fragments):
    from etl.common import safe_diagnostic

    result = safe_diagnostic(diagnostic)
    assert "supersecret" not in result
    assert "letmein" not in result
    assert "abc123" not in result
    assert "user:pass@" not in result
    assert all(fragment in result for fragment in expected_fragments)


def test_failed_live_feed_report_does_not_expose_url_credentials_or_query(tmp_path, monkeypatch):
    manifest = tmp_path / "private.json"
    manifest.write_text(json.dumps([{"name": "private", "kind": "who-gho"}]))
    monkeypatch.setattr(live, "_dispatch", lambda db, feed: (_ for _ in ()).throw(
        RuntimeError("GET https://user:pass@provider.example/feed?token=topsecret failed")
    ))
    with SessionLocal() as db:
        report = live.run_live(db, feeds_path=manifest, retries=0)
    diagnostic = report["private"]["error"]
    assert "topsecret" not in diagnostic and "user:pass@" not in diagnostic
    assert "[REDACTED]" in diagnostic
