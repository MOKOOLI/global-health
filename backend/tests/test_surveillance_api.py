import os
import tempfile
from datetime import date, timedelta

import numpy as np
import pytest

os.environ.setdefault("DATABASE_URL", f"sqlite:///{tempfile.mkdtemp()}/surv.db")

from fastapi.testclient import TestClient  # noqa: E402

from app.db import SessionLocal, init_db  # noqa: E402
from app.main import app  # noqa: E402
from app.models import Disease, Source  # noqa: E402
from etl import surveillance as S  # noqa: E402
from app import surveillance as SV  # noqa: E402
from app import routes_surv as R  # noqa: E402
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
    bra = next(x for x in r["rows"] if x["iso3"] == "BRA")
    assert bra["signal_eligible"] is True
    assert bra["signal_quality"]["reason"] is None
    assert bra["signal_quality"]["observed_weeks"] >= 8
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
    assert r["signal_eligible"] is True
    assert r["signal_quality"]["reason"] is None
    assert r["assessment"]["signal_phase"] == r["assessment"]["phase"]
    assert client.get("/api/surveillance/mpox/series/ZZZ").status_code == 404
    assert client.get("/api/surveillance/nope/status").status_code == 404
    assert client.get("/api/surveillance/mpox/status?as_of=garbage").status_code == 422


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



def test_signal_quality_excludes_synthetic_sources():
    quality = SV.signal_quality(np.asarray([10.0] * 26), source_synthetic=True)
    assert quality["eligible"] is False
    assert quality["status"] == "synthetic"
    assert quality["reason"] == "synthetic_source"


def test_signal_quality_requires_eight_observations_and_seventy_percent_coverage():
    sparse = np.asarray([10.0, np.nan, np.nan, 10.0, np.nan, 10.0, np.nan, 10.0, np.nan, 10.0])
    q_sparse = SV.signal_quality(sparse)
    assert q_sparse["eligible"] is False
    assert q_sparse["reason"] == "fewer_than_8_observed_weeks"

    low_coverage = np.asarray([10.0] * 8 + [np.nan] * 4)
    q_low = SV.signal_quality(low_coverage)
    assert q_low["eligible"] is False
    assert q_low["reason"] == "coverage_below_70_percent"

    complete = SV.signal_quality(np.asarray([10.0] * 26))
    assert complete["eligible"] is True
    assert complete["coverage"] == 1.0


def test_global_pattern_ignores_ineligible_rows():
    rows = [
        {"iso3": "AAA", "who_region": "AFRO", "phase": "epidemic", "trend": "rising",
         "stale": False, "signal_eligible": False, "intro": False},
        {"iso3": "BBB", "who_region": "EURO", "phase": "epidemic", "trend": "rising",
         "stale": False, "signal_eligible": True, "intro": False},
    ]
    p = SV.pattern(rows)
    assert p["level"] == "single_country"
    assert p["n_epidemic"] == 1


def test_surveillance_cache_signature_tracks_source_provenance(client):
    with SessionLocal() as db:
        disease = db.query(Disease).filter_by(slug="mpox").one()
        source = db.query(Source).filter_by(code="TEST").one()
        before = SV._signature(db, disease.id)
        source.is_synthetic = True
        db.commit()
        after = SV._signature(db, disease.id)
        source.is_synthetic = False
        db.commit()
        restored = SV._signature(db, disease.id)
    assert before != after
    assert restored == before



def test_real_provider_is_preferred_over_newer_synthetic_series(client):
    with SessionLocal() as db:
        disease = db.query(Disease).filter_by(slug="mpox").one()
        S.write_weekly(
            db, "mpox", "SYNTH_TEST",
            {"BRA": {START + timedelta(days=7 * (N + 5)): 999.0}},
        )
        synthetic = db.query(Source).filter_by(code="SYNTH_TEST").one()
        synthetic.is_synthetic = True
        db.commit()
        loaded = SV.load_disease(db, disease)
        assert loaded is not None
        assert loaded.series["BRA"].source_code == "TEST"


def test_historical_replay_and_frames_exclude_synthetic_sources(client):
    with SessionLocal() as db:
        disease = db.query(Disease).filter_by(slug="mpox").one()
        sources = db.query(Source).all()
        original_flags = {source.id: source.is_synthetic for source in sources}
        for source in sources:
            source.is_synthetic = True
        db.commit()
        loaded = SV.load_disease(db, disease)
        assert loaded is not None
        timeline = SV.replay(loaded)
        replay_frames = SV.frames(loaded, step=1)
        for source in sources:
            source.is_synthetic = original_flags[source.id]
        db.commit()
    assert timeline[-1]["n_epidemic"] == 0
    assert timeline[-1]["n_reporting"] == 0
    assert all(code == 0 for frame in replay_frames["codes"] for code in frame)
    assert all(level["level"] == "none" for level in replay_frames["levels"])


def test_board_cache_signature_tracks_source_provenance(client):
    with SessionLocal() as db:
        source = db.query(Source).filter_by(code="TEST").one()
        before = R._data_sig(db)
        source.is_synthetic = True
        db.commit()
        after = R._data_sig(db)
        source.is_synthetic = False
        db.commit()
        restored = R._data_sig(db)
    assert before != after
    assert restored == before


def test_signal_quality_boundary_and_available_window_semantics():
    # 14/20 is exactly 70%; 13/20 is below the coverage threshold.
    exact_threshold = SV.signal_quality(np.asarray([1.0] * 14 + [np.nan] * 6), window=20)
    below_threshold = SV.signal_quality(np.asarray([1.0] * 13 + [np.nan] * 7), window=20)
    assert exact_threshold["eligible"] is True
    assert exact_threshold["coverage"] == 0.7
    assert below_threshold["eligible"] is False
    assert below_threshold["reason"] == "coverage_below_70_percent"

    # Before a full 26-week history exists, coverage uses the available trailing history.
    short_history = SV.signal_quality(np.asarray([1.0] * 8))
    assert short_history["eligible"] is True
    assert short_history["window_weeks"] == 8
    assert short_history["coverage"] == 1.0


def test_signal_quality_handles_empty_nan_and_infinite_values():
    empty = SV.signal_quality(np.asarray([], dtype=float))
    all_missing = SV.signal_quality(np.asarray([np.nan] * 26))
    non_finite = SV.signal_quality(np.asarray([1.0] * 7 + [np.inf]))
    assert empty["eligible"] is False and empty["coverage"] == 0.0
    assert all_missing["reason"] == "fewer_than_8_observed_weeks"
    assert non_finite["observed_weeks"] == 7
    assert non_finite["eligible"] is False


@pytest.mark.parametrize("window", [0, -1])
def test_signal_quality_rejects_non_positive_window(window):
    with pytest.raises(ValueError, match="positive integer"):
        SV.signal_quality(np.asarray([1.0] * 8), window=window)


def test_signal_quality_rejects_non_vector_input():
    with pytest.raises(ValueError, match="one-dimensional"):
        SV.signal_quality(np.ones((2, 8)))


def test_quality_backtest_reports_causal_gate_sensitivity_and_limits(client):
    response = client.get("/api/surveillance/mpox/quality-backtest?step=5")
    assert response.status_code == 200
    report = response.json()
    assert report["method"] == "causal_historical_quality_sensitivity"
    assert report["thresholds"]["minimum_observed_weeks"] == 8
    assert report["thresholds"]["minimum_coverage"] == 0.70
    assert report["summary"]["country_weeks"] > 0
    assert 0.0 <= report["summary"]["eligibility_rate"] <= 1.0
    assert report["timeline"]
    assert report["interpretation"].startswith("Pattern changes measure sensitivity")
    assert sum(report["raw_pattern_weeks"].values()) == report["summary"]["weeks_evaluated"]
    assert sum(report["quality_gated_pattern_weeks"].values()) == report["summary"]["weeks_evaluated"]
    assert all("pattern_changed" in point for point in report["timeline"])
    assert report["timeline"][-1]["week_start"] == max(
        point["week_start"] for point in report["timeline"]
    )


def test_quality_backtest_all_synthetic_excludes_every_country_week(client):
    with SessionLocal() as db:
        disease = db.query(Disease).filter_by(slug="mpox").one()
        sources = db.query(Source).all()
        original_flags = {source.id: source.is_synthetic for source in sources}
        try:
            for source in sources:
                source.is_synthetic = True
            db.commit()
            SV._CACHE.pop(disease.id, None)
            loaded = SV.load_disease(db, disease)
            report = SV.quality_backtest(loaded, step=3)
        finally:
            for source in sources:
                source.is_synthetic = original_flags[source.id]
            db.commit()
            SV._CACHE.pop(disease.id, None)

    summary = report["summary"]
    assert summary["country_weeks"] > 0
    assert summary["eligible_country_weeks"] == 0
    assert summary["excluded_country_weeks"] == summary["country_weeks"]
    assert report["exclusion_reasons"]["synthetic_source"] == summary["country_weeks"]
    assert set(report["quality_gated_pattern_weeks"]) == {"none"}
    assert summary["weeks_with_pattern_change"] > 0


def test_quality_backtest_rejects_non_positive_step(client):
    with SessionLocal() as db:
        disease = db.query(Disease).filter_by(slug="mpox").one()
        loaded = SV.load_disease(db, disease)
        with pytest.raises(ValueError, match="positive integer"):
            SV.quality_backtest(loaded, step=0)


@pytest.mark.parametrize("window", [1.5, True, "8"])
def test_signal_quality_rejects_non_integer_window(window):
    with pytest.raises(ValueError, match="positive integer"):
        SV.signal_quality(np.asarray([1.0] * 8), window=window)


def test_series_detail_exposes_quality_aware_phase(client):
    with SessionLocal() as db:
        disease = db.query(Disease).filter_by(slug="mpox").one()
        sources = db.query(Source).all()
        original_flags = {source.id: source.is_synthetic for source in sources}
        try:
            for source in sources:
                source.is_synthetic = True
            db.commit()
            SV._CACHE.pop(disease.id, None)
            loaded = SV.load_disease(db, disease)
            detail = SV.series_detail(loaded, "BRA", None, False, "en")
        finally:
            for source in sources:
                source.is_synthetic = original_flags[source.id]
            db.commit()
            SV._CACHE.pop(disease.id, None)
    assert detail["signal_eligible"] is False
    assert detail["signal_quality"]["reason"] == "synthetic_source"
    assert detail["assessment"]["signal_phase"] == "no_data"


def test_signal_quality_uses_raw_source_values_not_smoothed_values(client):
    with SessionLocal() as db:
        disease = db.query(Disease).filter_by(slug="mpox").one()
        loaded = SV.load_disease(db, disease)
        sd = loaded.series["BRA"]
        original_y = sd.y
        raw_observed = int(np.isfinite(sd.raw[-26:]).sum())
        try:
            sd.y = np.full_like(sd.y, np.nan)
            quality = SV.signal_quality_at(sd, len(sd.y) - 1)
        finally:
            sd.y = original_y
    assert quality["observed_weeks"] == raw_observed
    assert quality["eligible"] is (raw_observed >= 8 and raw_observed / min(26, len(sd.raw)) >= 0.70)


def test_signal_quality_at_is_causal_and_does_not_use_future_weeks(client):
    with SessionLocal() as db:
        disease = db.query(Disease).filter_by(slug="mpox").one()
        loaded = SV.load_disease(db, disease)
        sd = loaded.series["BRA"]
        original_raw = sd.raw
        try:
            sd.raw = np.asarray([1.0] * 8 + [np.nan] * (len(sd.y) - 8))
            early = SV.signal_quality_at(sd, 6)
            later = SV.signal_quality_at(sd, 7)
        finally:
            sd.raw = original_raw
    assert early["eligible"] is False
    assert early["observed_weeks"] == 7
    assert later["eligible"] is True
    assert later["observed_weeks"] == 8


def test_surveillance_and_board_signatures_detect_in_place_value_corrections(client):
    with SessionLocal() as db:
        disease = db.query(Disease).filter_by(slug="mpox").one()
        observation = db.query(SV.SurveillanceWeekly).join(
            SV.SurveillanceSeries,
            SV.SurveillanceSeries.id == SV.SurveillanceWeekly.series_id,
        ).filter(SV.SurveillanceSeries.disease_id == disease.id).first()
        original = observation.value
        loaded_before = SV._signature(db, disease.id)
        board_before = R._data_sig(db)
        try:
            observation.value = float(original) + 1.0
            db.commit()
            loaded_after = SV._signature(db, disease.id)
            board_after = R._data_sig(db)
        finally:
            observation.value = original
            db.commit()
        loaded_restored = SV._signature(db, disease.id)
        board_restored = R._data_sig(db)
    assert loaded_before != loaded_after
    assert board_before != board_after
    assert loaded_restored == loaded_before
    assert board_restored == board_before


def test_ops_surveillance_source_health_reports_provider_coverage(client):
    response = client.get("/api/ops/surveillance-sources")
    assert response.status_code == 200
    payload = response.json()
    test_source = next(source for source in payload["sources"] if source["code"] == "TEST")
    assert test_source["series_count"] >= 4
    assert test_source["countries_count"] >= 4
    assert test_source["eligible_series"] >= 4
    assert test_source["ineligible_series"] == test_source["series_count"] - test_source["eligible_series"]
    assert test_source["trailing_coverage"] == 1.0
    assert test_source["data_freshness_state"] == "stale"


def test_ops_surveillance_source_health_detects_coverage_gaps(client):
    code = "QUALITY_MONITOR_TEST"
    sparse = {
        "BRA": {
            START + timedelta(days=7 * i): 10.0
            for i in [*range(17), 25]
        }
    }
    with SessionLocal() as db:
        S.write_weekly(db, "mpox", code, sparse)
    try:
        response = client.get("/api/ops/surveillance-sources")
        assert response.status_code == 200
        source = next(item for item in response.json()["sources"] if item["code"] == code)
        assert source["series_count"] == 1
        assert source["observed_weeks"] == 18
        assert source["expected_weeks"] == 26
        assert source["trailing_coverage"] == round(18 / 26, 4)
        assert source["eligible_series"] == 0
        assert source["exclusion_reasons"]["coverage_below_70_percent"] == 1
        assert source["series_with_gaps"] == 1
        assert source["max_gap_weeks"] == 8
    finally:
        with SessionLocal() as db:
            source = db.query(Source).filter_by(code=code).one_or_none()
            if source:
                series_ids = [row[0] for row in db.query(SV.SurveillanceSeries.id).filter_by(source_id=source.id).all()]
                if series_ids:
                    db.query(SV.SurveillanceWeekly).filter(
                        SV.SurveillanceWeekly.series_id.in_(series_ids)
                    ).delete(synchronize_session=False)
                    db.query(SV.SurveillanceSeries).filter(
                        SV.SurveillanceSeries.id.in_(series_ids)
                    ).delete(synchronize_session=False)
                db.delete(source)
                db.commit()


def test_ops_surveillance_source_health_marks_synthetic_provider(client):
    with SessionLocal() as db:
        source = db.query(Source).filter_by(code="TEST").one()
        original = source.is_synthetic
        try:
            source.is_synthetic = True
            db.commit()
            response = client.get("/api/ops/surveillance-sources")
            item = next(row for row in response.json()["sources"] if row["code"] == "TEST")
            assert item["source_quality_state"] == "synthetic"
            assert item["eligible_series"] == 0
            assert item["exclusion_reasons"]["synthetic_source"] == item["series_count"]
        finally:
            source.is_synthetic = original
            db.commit()
