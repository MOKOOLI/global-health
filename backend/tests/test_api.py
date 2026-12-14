import os
import tempfile

import pytest

_tmp = tempfile.mkdtemp()
os.environ["DATABASE_URL"] = f"sqlite:///{_tmp}/test.db"

from fastapi.testclient import TestClient  # noqa: E402

from app.db import SessionLocal, init_db  # noqa: E402
from app.main import app  # noqa: E402
from app.models import Country, Indicator, Observation, Source, SourceSchedule  # noqa: E402
from sqlalchemy import func, select  # noqa: E402
from etl.demo import load_demo  # noqa: E402
from etl.reference import seed_all  # noqa: E402


@pytest.fixture(scope="module")
def client():
    init_db()
    with SessionLocal() as db:
        seed_all(db, with_world_bank=False)
        load_demo(db, max_countries=60)
    with TestClient(app) as c:
        yield c


def test_public_status_reports_api_database_and_data_catalogue(client):
    response = client.get("/api/status")
    assert response.status_code == 200
    body = response.json()
    assert body["service"] == "Global Health Atlas API"
    assert body["status"] == "operational"
    assert body["checks"]["api"]["status"] == "operational"
    assert body["checks"]["database"]["status"] == "operational"
    assert body["checks"]["data_catalogue"]["status"] == "operational"
    assert body["data"]["countries"] > 0
    assert body["data"]["observations"] > 0
    assert body["uptime_seconds"] >= 0
    assert "does not probe upstream data providers" in body["scope_note"]



def test_data_freshness_separates_retrieval_age_from_data_year_and_excludes_synthetic(client):
    from datetime import datetime, timedelta

    with SessionLocal() as db:
        country = db.scalar(select(Country))
        source = Source(
            code="freshness-test-source", name="Freshness test source",
            url="https://example.org", is_synthetic=False,
        )
        db.add(source)
        db.flush()
        indicator = Indicator(
            code="freshness-test-indicator", source_id=source.id,
            measure="incidence", unit="per_100k", name_en="Freshness test indicator",
        )
        db.add(indicator)
        db.flush()
        schedule = SourceSchedule(source_id=source.id, cadence_days=30, grace_days=7, cadence_label="monthly", reference_url="https://example.org/schedule")
        db.add(schedule)
        db.add(Observation(
            country_iso3=country.iso3, indicator_id=indicator.id,
            year=2018, sex="ALL", age_group="ALL", value=1.0,
            data_quality="reported", retrieved_at=datetime.utcnow() - timedelta(days=5),
        ))
        db.commit()

    response = client.get("/api/data-freshness")
    assert response.status_code == 200
    body = response.json()
    item = next(x for x in body["indicators"] if x["indicator_code"] == "freshness-test-indicator")
    assert item["retrieval_status"] == "fresh"
    assert item["latest_data_year"] == 2018
    assert item["retrieval_age_days"] >= 4
    assert item["cadence"]["label"] == "monthly"
    assert item["cadence"]["status"] == "on_schedule"
    assert item["cadence"]["expected_interval_days"] == 30
    assert not any(x["indicator_code"] == "demo-tuberculosis-incidence" for x in body["indicators"])
    assert "observation year" in body["methodology"]

def test_data_quality_flags_domain_errors_and_extreme_values_without_mutating_data(client):
    with SessionLocal() as db:
        country = db.scalar(select(Country))
        source = Source(
            code="quality-screen-test-source", name="Quality screen test source",
            url="https://example.org", is_synthetic=False,
        )
        db.add(source)
        db.flush()
        count_indicator = Indicator(
            code="quality-screen-count", source_id=source.id,
            measure="incidence", unit="count", name_en="Quality screen count",
        )
        percent_indicator = Indicator(
            code="quality-screen-percent", source_id=source.id,
            measure="coverage", unit="percent", name_en="Quality screen percent",
        )
        db.add_all([count_indicator, percent_indicator])
        db.flush()
        for year, value in zip(range(2010, 2018), [8, 9, 10, 11, 12, 13, 14, 1000]):
            db.add(Observation(
                country_iso3=country.iso3, indicator_id=count_indicator.id,
                year=year, sex="ALL", age_group="ALL", value=float(value),
                data_quality="reported",
            ))
        db.add(Observation(
            country_iso3=country.iso3, indicator_id=percent_indicator.id,
            year=2020, sex="ALL", age_group="ALL", value=150.0,
            low=0.0, high=100.0, data_quality="reported",
        ))
        db.commit()

    before = None
    with SessionLocal() as db:
        before = db.scalar(select(func.count(Observation.id)))
    response = client.get("/api/data-quality")
    assert response.status_code == 200
    body = response.json()
    assert body["summary"]["issues_by_type"]["statistical_outlier"] >= 1
    assert body["summary"]["issues_by_type"]["percentage_out_of_range"] >= 1
    assert body["summary"]["issues_by_type"]["value_outside_interval"] >= 1
    assert any(issue["indicator_code"] == "quality-screen-count" and issue["type"] == "statistical_outlier"
               for issue in body["issues"])
    assert body["scope"]["truncated"] is False
    with SessionLocal() as db:
        after = db.scalar(select(func.count(Observation.id)))
    assert after == before


def test_meta_flags_synthetic(client):
    m = client.get("/api/meta").json()
    assert m["has_synthetic"] is True
    assert m["counts"]["diseases"] >= 60
    assert "incidence" in m["measures"]


def test_search_persian_and_icd(client):
    assert any(d["slug"] == "tuberculosis" for d in client.get("/api/search", params={"q": "سل"}).json()["diseases"])
    assert any(d["slug"] == "tuberculosis" for d in client.get("/api/search", params={"q": "A15"}).json()["diseases"])


def test_disease_detail_default_indicator(client):
    d = client.get("/api/diseases/tuberculosis").json()
    assert d["default_indicator"] == "demo-tuberculosis-incidence"
    assert d["indicators"][0]["source"]["is_synthetic"] is True


def test_map_trend_ranking(client):
    code = "demo-tuberculosis-incidence"
    m = client.get(f"/api/indicators/{code}/map").json()
    assert m["year"] == 2022 and m["n"] == 60 and len(m["breaks"]) == 6
    iso = m["data"][0]["iso3"]
    t = client.get(f"/api/indicators/{code}/trend", params={"countries": f"{iso},ZZZ", "forecast": True}).json()
    assert len(t["series"]) == 1 and len(t["series"][0]["points"]) == 23
    assert len(t["series"][0]["forecast"]["points"]) == 5
    r = client.get(f"/api/indicators/{code}/ranking", params={"limit": 5}).json()
    assert [x["rank"] for x in r["rows"]] == [1, 2, 3, 4, 5]
    assert r["rows"][0]["value"] >= r["rows"][1]["value"]


def test_age_group_filter_and_trend_metadata(client):
    code = "demo-tuberculosis-incidence"
    base = client.get(f"/api/indicators/{code}/map").json()
    iso = base["data"][0]["iso3"]
    with SessionLocal() as db:
        indicator = db.scalar(select(Indicator).where(Indicator.code == code))
        db.add(Observation(
            country_iso3=iso,
            indicator_id=indicator.id,
            year=base["year"],
            sex="ALL",
            age_group="ASR",
            value=12.34,
            low=10.0,
            high=14.0,
            data_quality="modeled",
        ))
        db.commit()

    asr_map = client.get(f"/api/indicators/{code}/map", params={"age": "ASR"}).json()
    assert asr_map["n"] == 1
    assert asr_map["selected_age_group"] == "ASR"
    assert asr_map["data"][0]["value"] == pytest.approx(12.34)
    assert "ASR" in asr_map["age_groups"]

    trend = client.get(
        f"/api/indicators/{code}/trend",
        params={"countries": iso, "age": "ASR"},
    ).json()
    assert "ASR" in trend["age_groups"]
    assert trend["series"][0]["points"][0]["value"] == pytest.approx(12.34)


def test_unknown_indicator_404(client):
    assert client.get("/api/indicators/nope/map").status_code == 404


def test_country_profile_sorted(client):
    p = client.get("/api/countries/DEU/profile", params={"lang": "fa"}).json()
    ratios = [i.get("ratio_to_median") or 0 for i in p["items"]]
    assert ratios == sorted(ratios, reverse=True) and p["items"]


def test_insights_templates_and_caveats(client):
    i = client.get("/api/insights", params={"indicator": "demo-malaria-incidence", "country": "DEU", "lang": "fa"}).json()
    keys = [f["key"] for f in i["findings"]]
    assert "latest" in keys and "caveat_quality" in keys and i["synthetic"] is True
    assert all(f["text_fa"] and f["text_en"] for f in i["findings"])


def test_insights_narrate_falls_back_without_ollama(client):
    i = client.get("/api/insights", params={"indicator": "demo-malaria-incidence", "country": "DEU", "narrate": True}).json()
    assert i["narrative"]["ai_generated"] is False and i["narrative"]["text"]


def test_research_export_xlsx_contains_observations_sources_and_notes(client):
    import io
    from openpyxl import load_workbook

    response = client.get("/api/research/export.xlsx", params={
        "indicators": "demo-tuberculosis-incidence",
        "countries": "DEU",
        "year_from": 2020,
        "year_to": 2022,
    })
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
    workbook = load_workbook(io.BytesIO(response.content), read_only=True)
    assert {"Observations", "Export notes", "Sources"}.issubset(set(workbook.sheetnames))
    sheet = workbook["Observations"]
    assert sheet.max_row >= 2
    headers = [cell.value for cell in next(sheet.iter_rows(min_row=1, max_row=1))]
    assert "synthetic_flag" in headers
    assert "source_license" in headers
    notes = list(workbook["Export notes"].values)
    assert any(row[0] == "Missing values" for row in notes)


def test_research_export_pdf_is_a_valid_pdf_with_filtered_observations(client):
    response = client.get("/api/research/export.pdf", params={
        "indicators": "demo-tuberculosis-incidence",
        "countries": "DEU",
        "year_from": 2020,
        "year_to": 2022,
    })
    assert response.status_code == 200
    assert response.headers["content-type"] == "application/pdf"
    assert response.content.startswith(b"%PDF-")
    assert "global-health-research-report.pdf" in response.headers["content-disposition"]



def test_resilience_admin_endpoints_require_configured_token(client, monkeypatch):
    monkeypatch.delenv("RESILIENCE_ADMIN_TOKEN", raising=False)
    history = client.get("/api/resilience/events")
    assert history.status_code == 503
    simulation = client.post("/api/resilience/simulate", json={"scenario": "database_outage"})
    assert simulation.status_code == 503


def test_api_performance_metrics_aggregate_route_latency_without_query_data(client):
    first = client.get("/api/countries", params={"q": "Germany"})
    second = client.get("/api/countries", params={"q": "France"})
    assert first.status_code == 200 and second.status_code == 200
    response = client.get("/api/metrics/performance", params={"days": 1})
    assert response.status_code == 200
    body = response.json()
    assert body["totals"]["requests"] >= 2
    endpoint = next(item for item in body["endpoints"] if item["route"] == "/api/countries")
    assert endpoint["requests"] >= 2
    assert endpoint["average_latency_ms"] >= 0
    assert endpoint["p95_latency_bucket_ms"] in ("100", "300", "1000", ">1000")
    assert "Germany" not in str(body) and "France" not in str(body)
    assert "No IP addresses" in body["methodology"]


def test_api_performance_metrics_validate_window(client):
    assert client.get("/api/metrics/performance", params={"days": 2}).status_code == 422
