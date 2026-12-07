import os
import tempfile
from datetime import date, timedelta

import numpy as np
import pytest

os.environ.setdefault("DATABASE_URL", f"sqlite:///{tempfile.mkdtemp()}/surv.db")

from fastapi.testclient import TestClient  # noqa: E402

from app.db import SessionLocal, init_db  # noqa: E402
from app.main import app  # noqa: E402
from app import surveillance as SV  # noqa: E402
from etl import surveillance as S  # noqa: E402
from etl.reference import seed_all  # noqa: E402

START = date(2022, 1, 3)  # a Monday
N = 90


def _series(outbreak=False, seed=0):
    rng = np.random.default_rng(seed)
    y = rng.poisson(40, N).astype(float)
    if outbreak:
        y[-6:] = (y[-6:] * np.exp(0.5 * np.arange(1, 7))).round()
    return {START + timedelta(days=7 * i): float(v) for i, v in enumerate(y)}


@pytest.fixture(scope="module")
def client():
    init_db()
    with SessionLocal() as db:
        seed_all(db, with_world_bank=False)
        data = {"BRA": _series(True, 1), "IND": _series(True, 2), "FRA": _series(False, 3),
                "KEN": _series(False, 4)}
        S.write_weekly(db, "mpox", "TEST", data)
    with TestClient(app) as c:
        yield c


def test_meta_and_diseases(client):
    m = client.get("/api/surveillance/meta").json()
    assert "pandemic_pattern" in m["patterns"] and m["pattern_note"]
    ds = client.get("/api/surveillance/diseases").json()
    m = next(d for d in ds if d["slug"] == "mpox")
    assert m["n_countries"] >= 4


def test_status_flags_outbreak_countries(client):
    r = client.get("/api/surveillance/mpox/status").json()
    ph = {x["iso3"]: x["phase"] for x in r["rows"]}
    assert ph["BRA"] in ("epidemic", "watch") and ph["FRA"] not in ("epidemic",)
    assert r["pattern"]["level"] != "none"
    assert r["weeks_behind_today"] > 0  # fixture data is old: UI must warn


def test_as_of_time_machine_uses_only_past_data(client):
    early = (START + timedelta(days=7 * 40)).isoformat()
    r = client.get(f"/api/surveillance/mpox/status?as_of={early}").json()
    assert r["as_of"] == early
    assert all(x["phase"] != "epidemic" for x in r["rows"])


def test_series_detail_and_errors(client):
    r = client.get("/api/surveillance/mpox/series/bra?lang=fa").json()
    assert r["assessment"]["phase"] in ("epidemic", "watch") and r["points"] and r["findings"]
    assert r["source"]["code"] == "TEST" and r["source"]["is_synthetic"] is False
    status = client.get("/api/surveillance/mpox/status").json()
    assert all("source_is_synthetic" in row for row in status["rows"])
    assert client.get("/api/surveillance/mpox/series/ZZZ").status_code == 404
    assert client.get("/api/surveillance/nope/status").status_code == 404
    assert client.get("/api/surveillance/mpox/status?as_of=garbage").status_code == 422


def test_aggregate_pattern_excludes_synthetic_series():
    rows = [
        dict(iso3="BRA", who_region="AMR", phase="epidemic", trend="rising", stale=False),
        dict(iso3="USA", who_region="AMR", phase="epidemic", trend="rising", stale=False,
             source_is_synthetic=True),
    ]
    result = SV.pattern(rows)
    assert result["n_reporting"] == 1
    assert result["n_epidemic"] == 1


def test_source_profiles_are_transparent_and_exclude_synthetic_from_live_label(client):
    response = client.get("/api/surveillance/mpox/sources")
    assert response.status_code == 200
    payload = response.json()
    assert "not a scientific validity" in payload["note"]
    profile = next(x for x in payload["sources"] if x["code"] == "TEST")
    assert profile["countries"] >= 4
    assert profile["is_synthetic"] is False
    assert "completeness" in profile
    if profile["expected_points"] > 0:
        assert 0 <= profile["completeness"] <= 1
    else:
        assert profile["completeness"] is None
    assert profile["provenance_complete"] is False  # test fixture has no verified source citation
    assert profile["freshness_band"] in ("recent", "delayed", "stale", "unknown")


def test_source_monitoring_is_explicit_and_excludes_synthetic(client):
    response = client.get("/api/surveillance/mpox/monitoring")
    assert response.status_code == 200
    payload = response.json()
    assert payload["scope"] == "current_snapshot"
    assert "not a scientific validity" in payload["note"]
    assert payload["rules"]["minimum_completeness"] == 0.8
    assert all(not row["code"].startswith("SYNTH") for row in payload["sources"])
    assert all("flags" in row and row["status"] in ("ok", "notice", "warning")
               for row in payload["sources"])
    assert client.get("/api/surveillance/unknown/monitoring").status_code == 404



def test_source_alerts_are_read_only_stable_and_exclude_synthetic(client):
    first = client.get("/api/surveillance/mpox/sources/alerts")
    second = client.get("/api/surveillance/mpox/sources/alerts")
    assert first.status_code == 200
    payload = first.json()
    assert payload["scope"] == "read_only_operational_alerts"
    assert "not outbreak alerts" in payload["note"]
    assert payload["active_count"] == len(payload["alerts"])
    assert all(item["status"] == "active" for item in payload["alerts"])
    assert all(not item["source_code"].startswith("SYNTH") for item in payload["alerts"])
    assert [item["alert_id"] for item in payload["alerts"]] == [
        item["alert_id"] for item in second.json()["alerts"]
    ]
    assert client.get("/api/surveillance/unknown/sources/alerts").status_code == 404


def test_source_alert_lifecycle_requires_secret_and_records_transitions(client, monkeypatch):
    from app.config import settings

    settings.source_alert_admin_key = None
    alerts = client.get("/api/surveillance/mpox/sources/alerts").json()["alerts"]
    assert alerts
    alert_id = alerts[0]["alert_id"]
    url = f"/api/surveillance/mpox/sources/alerts/{alert_id}/lifecycle"
    payload = {"action": "acknowledge", "actor": "qa", "note": "Reviewed source metadata"}
    assert client.post(url, json=payload).status_code == 503

    settings.source_alert_admin_key = "test-secret"
    assert client.post(url, json=payload, headers={"X-Source-Alert-Admin-Key": "wrong"}).status_code == 403
    ack = client.post(url, json=payload, headers={"X-Source-Alert-Admin-Key": "test-secret"})
    assert ack.status_code == 200
    updated = client.get("/api/surveillance/mpox/sources/alerts").json()
    item = next(row for row in updated["alerts"] if row["alert_id"] == alert_id)
    assert item["status"] == "acknowledged"
    assert item["last_action"]["actor"] == "qa"

    resolved = client.post(url, json={"action": "resolve", "actor": "qa"},
        headers={"X-Source-Alert-Admin-Key": "test-secret"})
    assert resolved.status_code == 200
    item = next(row for row in client.get("/api/surveillance/mpox/sources/alerts").json()["alerts"]
                if row["alert_id"] == alert_id)
    assert item["status"] == "resolved"

    reopened = client.post(url, json={"action": "reopen", "actor": "qa"},
        headers={"X-Source-Alert-Admin-Key": "test-secret"})
    assert reopened.status_code == 200
    item = next(row for row in client.get("/api/surveillance/mpox/sources/alerts").json()["alerts"]
                if row["alert_id"] == alert_id)
    assert item["status"] == "active"
    assert [event["action"] for event in item["history"][:3]] == ["reopen", "resolve", "acknowledge"]
    settings.source_alert_admin_key = None


def test_source_readiness_is_explainable_and_excludes_synthetic(client):
    response = client.get("/api/surveillance/mpox/sources/readiness")
    assert response.status_code == 200
    payload = response.json()
    assert payload["scope"] == "observed_sources_only"
    assert "not scientific validity" in payload["note"]
    assert payload["weights"] == {"freshness": 0.4, "completeness": 0.4, "provenance": 0.2}
    assert all(not row["code"].startswith("SYNTH") for row in payload["sources"])
    row = next(item for item in payload["sources"] if item["code"] == "TEST")
    assert 0 <= row["operational_readiness_index"] <= 100
    assert {part["key"] for part in row["components"]} == {"freshness", "completeness", "provenance"}
    assert row["countries"] >= 4
    assert client.get("/api/surveillance/unknown/sources/readiness").status_code == 404





def test_source_history_requires_two_snapshots_and_tracks_metadata(client):
    first = client.get("/api/surveillance/mpox/sources/history").json()
    assert first["scope"] == "persisted_snapshots"
    test_source_id = None
    with SessionLocal() as db:
        from sqlalchemy import select
        from app.models import Source, Disease
        src = db.scalar(select(Source).where(Source.code == "TEST"))
        disease = db.scalar(select(Disease).where(Disease.slug == "mpox"))
        test_source_id = (src.id, disease.id)
        src.license = "Updated test licence"
        db.flush()
        # A second successful ETL write creates a new auditable snapshot.
        S.write_weekly(db, "mpox", "TEST", {"BRA": {START + timedelta(days=7 * (N - 1)): 999.0}})
    second = client.get("/api/surveillance/mpox/sources/history").json()
    profile = next(x for x in second["sources"] if x["code"] == "TEST")
    assert len(profile["snapshots"]) >= 2
    assert any(change["code"] == "source_metadata_changed" for change in profile["changes"])
    assert client.get("/api/surveillance/unknown/sources/history").status_code == 404





def test_source_observatory_aggregates_real_snapshot_timeline(client):
    response = client.get("/api/surveillance/mpox/sources/observatory")
    assert response.status_code == 200
    payload = response.json()
    assert payload["scope"] == "persisted_real_source_snapshots"
    assert "not scientific validity" in payload["note"]
    assert payload["snapshots"] == len(payload["timeline"])
    assert payload["timeline"]
    point = payload["timeline"][-1]
    assert point["sources_reporting"] >= 1
    assert point["source_country_pairs"] >= 1
    assert point["observed_points"] >= 1
    assert point["expected_points"] >= point["observed_points"]
    assert client.get("/api/surveillance/unknown/sources/observatory").status_code == 404


def test_board_and_replay(client):
    b = client.get("/api/surveillance/board").json()
    assert b and b[0]["pattern"]["label"]
    rp = client.get("/api/surveillance/mpox/replay").json()
    assert rp["timeline"]


# ---- connector parsers (offline fixtures; live endpoints are NOT exercised) ----

def test_mmwr_week_start_is_sunday():
    assert S.mmwr_week_start(2024, 1) == date(2023, 12, 31)
    assert S.mmwr_week_start(2024, 10).weekday() == 6


def test_to_weeks_drops_partial_weeks():
    daily = {date(2024, 1, 1) + timedelta(days=i): 1.0 for i in range(17)}  # 2 full weeks + 3 days
    w = S.to_weeks(daily)
    assert list(w.values()) == [7.0, 7.0]


def test_parse_owid_and_csv():
    owid = "date,iso_code,new_cases\n2024-01-01,BRA,5\n2024-01-08,BRA,7\n2024-01-15,BRA,9\n2024-01-08,OWID_WRL,99\n"
    w = S.parse_owid_mpox(owid, {"BRA"})
    assert set(w) == {"BRA"} and len(w["BRA"]) == 2  # last (incomplete) week dropped
    assert w["BRA"][date(2024, 1, 8)] == 7.0


def test_parse_nndss_rows():
    rows = [dict(states="US RESIDENTS", year="2024", week="3", label="Measles", m1="4"),
            dict(states="US RESIDENTS", year="2024", week="4", label="Measles", m1="6"),
            dict(states="OHIO", year="2024", week="4", label="Measles", m1="1")]
    w = S.parse_nndss_rows(rows, "Measles", ["US RESIDENTS"])
    assert sorted(w["USA"].values()) == [4.0, 6.0]
    with pytest.raises(ValueError):
        S.parse_nndss_rows([dict(a=1)], "Measles", ["X"])


def test_parse_delphi_rejects_error_payload():
    with pytest.raises(ValueError):
        S.parse_delphi_fluview(dict(result=-2, message="no results"))
