import json
import os
import tempfile

import pytest
from fastapi.testclient import TestClient

from app.db import SessionLocal, init_db
from app.main import app
from etl.live import run_live, validate_feeds
from etl.reference import seed_all

@pytest.fixture(scope="module")
def client():
    init_db()
    with SessionLocal() as db:
        seed_all(db, with_world_bank=False)
    with TestClient(app) as test_client:
        yield test_client

def test_liveness_is_independent_and_readiness_checks_database(client):
    assert client.get("/api/health/live").json() == {"status": "alive"}
    assert client.get("/api/health/ready").json() == {"status": "ready"}

def test_security_headers_are_present(client):
    response = client.get("/api/health/live")
    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["x-frame-options"] == "DENY"
    assert response.headers["referrer-policy"] == "strict-origin-when-cross-origin"
    assert "geolocation=()" in response.headers["permissions-policy"]

def test_ops_summary_separates_feed_freshness_and_synthetic_sources(client):
    result = client.get("/api/ops/summary").json()
    assert set(result["source_freshness"]) == {"fresh", "stale", "failed", "never_succeeded", "unclassified"}
    assert isinstance(result["synthetic_sources"], int)
    assert "latest_failure" in result

@pytest.mark.parametrize("value", [None, {}, "[]", 1, 0, True, False, "feed", [None], [1]])
def test_feed_manifest_requires_json_array_of_objects(value):
    with pytest.raises(ValueError):
        validate_feeds(value)

@pytest.mark.parametrize("name", [None, "", " ", "\t", "\n", 1, 0, False, [], {}])
def test_feed_manifest_rejects_invalid_names(name):
    with pytest.raises(ValueError, match="name"):
        validate_feeds([{"name": name, "kind": "who-gho"}])

@pytest.mark.parametrize("kind", [None, "", "WHO-GHO", "who", "unknown", 1, 0, False, [], {}])
def test_feed_manifest_rejects_unknown_kinds(kind):
    with pytest.raises(ValueError, match="unsupported"):
        validate_feeds([{"name": "feed", "kind": kind}])

@pytest.mark.parametrize("enabled", ["true", "false", 1, 0, None, [], {}, "yes", "no", ""])
def test_feed_manifest_requires_boolean_enabled(enabled):
    with pytest.raises(ValueError, match="enabled must be a boolean"):
        validate_feeds([{"name": "feed", "kind": "who-gho", "enabled": enabled}])

@pytest.mark.parametrize("retries", [-1, -10, 11, 100, 999, 1.5, "2", None, True, False])
def test_run_live_rejects_invalid_retry_counts(retries):
    with pytest.raises(ValueError, match="retries"):
        run_live(None, feeds_path="/does/not/exist.json", retries=retries)

@pytest.mark.parametrize("only", [1, "feed", {}, set(), ( "feed", ), [1], [None], [True], [""], ["   "]])
def test_run_live_rejects_invalid_feed_filters(only, tmp_path):
    path = tmp_path / "feeds.json"
    path.write_text(json.dumps([{"name": "feed", "kind": "who-gho"}]), encoding="utf-8")
    if only == [""] or only == ["   "]:
        with pytest.raises(ValueError, match="blank"):
            run_live(None, only=only, feeds_path=path)
    else:
        with pytest.raises(ValueError, match="only must be"):
            run_live(None, only=only, feeds_path=path)

@pytest.mark.parametrize("geo", [None, [], "", [" "], [""], [None], [1], {}, "CA", ["FILL_ME"], ["fill_me"]])
def test_enabled_nndss_requires_real_geo_values(geo):
    with pytest.raises(ValueError):
        validate_feeds([{"name": "nndss", "kind": "cdc-nndss", "enabled": True,
                         "disease": "measles", "label": "Measles", "geo": geo}])

@pytest.mark.parametrize("country_kind", ["planet", "ISO3", "iso-3", "", None, 1, False, [], {}, "country"])
def test_csv_feed_rejects_unsupported_country_identifiers(country_kind):
    with pytest.raises(ValueError, match="country_kind"):
        validate_feeds([{"name": "csv", "kind": "csv", "source": "data.csv", "disease": "mpox",
                         "date_col": "date", "value_col": "cases", "country_col": "country",
                         "country_kind": country_kind}])

@pytest.mark.parametrize("cumulative", ["true", "false", 1, 0, None, [], {}, "yes", "no", "1"])
def test_csv_feed_requires_boolean_cumulative_flag(cumulative):
    with pytest.raises(ValueError, match="cumulative must be a boolean"):
        validate_feeds([{"name": "csv", "kind": "csv", "source": "data.csv", "disease": "mpox",
                         "date_col": "date", "value_col": "cases", "country_col": "country",
                         "cumulative": cumulative}])

@pytest.mark.parametrize("field,value", [
    ("disease", ""), ("disease", None), ("label", ""), ("label", None),
    ("geo", []), ("geo", None), ("geo", ["FILL_ME"]), ("geo", ["CA", "FILL_ME"]),
    ("label", "FILL_ME"), ("label", "fill_me"),
])
def test_enabled_nndss_rejects_missing_or_placeholder_configuration(field, value):
    feed = {"name": "nndss", "kind": "cdc-nndss", "enabled": True,
            "disease": "measles", "label": "Measles", "geo": ["CA"]}
    feed[field] = value
    with pytest.raises(ValueError):
        validate_feeds([feed])

@pytest.mark.parametrize("field", ["source", "disease", "date_col", "value_col", "country_col"])
def test_enabled_csv_feed_requires_each_mapping_field(field):
    feed = {"name": "csv", "kind": "csv", "source": "data.csv", "disease": "mpox",
            "date_col": "date", "value_col": "cases", "country_col": "country"}
    feed[field] = ""
    with pytest.raises(ValueError, match="missing required fields"):
        validate_feeds([feed])

def test_disabled_incomplete_nndss_template_is_allowed():
    result = validate_feeds([{"name": "nndss", "kind": "cdc-nndss", "enabled": False, "hint": "configure later"}])
    assert result[0]["enabled"] is False

def test_feed_validation_does_not_mutate_input():
    original = {"name": "  feed  ", "kind": "who-gho"}
    validate_feeds([original])
    assert original["name"] == "  feed  "

def test_feed_filter_trims_whitespace_and_rejects_unknown_names(tmp_path):
    path = tmp_path / "feeds.json"
    path.write_text(json.dumps([{"name": "feed", "kind": "who-gho"}]), encoding="utf-8")
    # No feed is dispatched here because a syntactically valid selected feed is deliberately disabled.
    path.write_text(json.dumps([{"name": "feed", "kind": "who-gho", "enabled": False}]), encoding="utf-8")
    assert run_live(None, only=[" feed "], feeds_path=path) == {"feed": {"status": "disabled", "hint": ""}}
    with pytest.raises(ValueError, match="unknown feed"):
        run_live(None, only=["missing"], feeds_path=path)

def test_ops_summary_does_not_expose_database_connection_details(client):
    payload = client.get("/api/ops/summary").json()
    serialized = json.dumps(payload).lower()
    assert "postgresql://" not in serialized
    assert "password=" not in serialized

def test_atom_feed_escapes_untrusted_url_attribute(client):
    import xml.etree.ElementTree as ET
    from app.db import SessionLocal
    from app.models import OutbreakAlert

    malicious_url = 'https://example.test/path?x="><script>alert(1)</script>'
    with SessionLocal() as db:
        db.add(OutbreakAlert(title="Quoted \"alert\"", url=malicious_url, source="TEST"))
        db.commit()
    response = client.get("/api/feeds/signals.atom", params={"min_level": "watch", "lang": "en"})
    assert response.status_code == 200
    assert "&gt;" in response.text
    assert "<script>" not in response.text
    root = ET.fromstring(response.content)
    hrefs = [node.attrib["href"] for node in root.iter() if node.tag.endswith("link")]
    assert malicious_url in hrefs

@pytest.mark.parametrize("kind,field,value", [
    ("csv", "source", 123), ("csv", "disease", {}), ("csv", "date_col", 1),
    ("csv", "value_col", None), ("csv", "country_col", []),
    ("cdc-nndss", "disease", 123), ("cdc-nndss", "label", {}),
    ("who-gho", "only", "TB"), ("who-gho", "only", [1]), ("who-gho", "only", [" "]),
])
def test_feed_manifest_rejects_wrong_field_types(kind, field, value):
    if kind == "csv":
        feed = {"name": "csv", "kind": "csv", "source": "data.csv", "disease": "mpox",
                "date_col": "date", "value_col": "cases", "country_col": "country"}
    elif kind == "cdc-nndss":
        feed = {"name": "nndss", "kind": "cdc-nndss", "disease": "measles", "label": "Measles", "geo": ["CA"]}
    else:
        feed = {"name": "who", "kind": "who-gho"}
    feed[field] = value
    with pytest.raises(ValueError):
        validate_feeds([feed])

def test_annual_csv_parser_skips_invalid_values_and_confidence_intervals():
    from etl.annual_csv import parse_annual_rows

    payload = """iso3,year,value,low,high
USA,2020,10,8,12
USA,2021,-1,0,2
USA,2022,4,5,6
USA,2023,4,1,3
USA,2024,nan,0,2
USA,2025,inf,0,2
USA,2026,2,3,1
USA,2026.5,2,1,3
USA,2200,2,1,3
"""
    rows, unmatched = parse_annual_rows(
        payload, country_col="iso3", year_col="year", value_col="value",
        low_col="low", high_col="high", country_kind="iso3",
    )
    assert unmatched == []
    assert len(rows) == 1
    assert rows[0]["value"] == 10
    assert rows[0]["low"] == 8 and rows[0]["high"] == 12


def test_annual_csv_parser_rejects_duplicate_observation_strata():
    from etl.annual_csv import parse_annual_rows

    payload = """iso3,year,value
USA,2020,1
USA,2020,2
"""
    with pytest.raises(ValueError, match="duplicate annual observation"):
        parse_annual_rows(payload, country_col="iso3", year_col="year", value_col="value")


@pytest.mark.parametrize("country_kind,quality", [
    ("continent", "reported"), ("iso3", "guessed"), ("", "estimated"),
    ("iso2", "modelled"), ("name", "synthetic"), (None, "reported"),
])
def test_annual_csv_parser_rejects_unknown_key_and_quality_modes(country_kind, quality):
    from etl.annual_csv import parse_annual_rows

    with pytest.raises(ValueError):
        parse_annual_rows(
            "iso3,year,value\nUSA,2020,1\n", country_col="iso3", year_col="year",
            value_col="value", country_kind=country_kind, data_quality=quality,
        )


@pytest.mark.parametrize("iso3,weeks,metric,unit", [
    ("us", {}, "new_cases", "count"),
    ("USA", [], "new_cases", "count"),
    ("USA", {"2024-01-01": 1}, "new_cases", "count"),
    ("USA", {__import__("datetime").date(2024, 1, 2): 1}, "new_cases", "count"),
    ("USA", {__import__("datetime").date(2024, 1, 1): -1}, "new_cases", "count"),
    ("USA", {__import__("datetime").date(2024, 1, 1): float("nan")}, "new_cases", "count"),
    ("USA", {__import__("datetime").date(2024, 1, 1): float("inf")}, "new_cases", "count"),
    ("USA", {__import__("datetime").date(2024, 1, 1): True}, "new_cases", "count"),
    ("USA", {__import__("datetime").date(2024, 1, 1): 101}, "ili_pct", "percent"),
    ("USA", {__import__("datetime").date(2024, 1, 1): 2}, "ili_pct", "count"),
    ("USA", {__import__("datetime").date(2024, 1, 1): 2}, "new_cases", "percent"),
    ("USA", {__import__("datetime").date(2024, 1, 1): 2}, "unknown_metric", "count"),
])
def test_weekly_surveillance_writer_rejects_invalid_observations(iso3, weeks, metric, unit):
    from etl.surveillance import write_weekly

    with SessionLocal() as db:
        with pytest.raises(ValueError):
            write_weekly(db, "covid-19", "TEST", {iso3: weeks}, metric=metric, unit=unit)


def test_weekly_surveillance_writer_accepts_nonnegative_monday_counts():
    from datetime import date
    from etl.surveillance import write_weekly

    with SessionLocal() as db:
        result = write_weekly(db, "covid-19", "TEST_WEEKLY", {"USA": {
            date(2024, 1, 1): 0, date(2024, 1, 7): 2, date(2024, 1, 8): 5,
        }})
    assert result["series"] == 1 and result["rows"] == 3

def test_annual_loader_skips_unknown_iso3_without_foreign_key_failure(client, tmp_path):
    from etl.annual_csv import load_annual_csv

    source = tmp_path / "unknown-country.csv"
    source.write_text("""iso3,year,value
ZZZ,2020,12
USA,2020,8
""", encoding="utf-8")
    with SessionLocal() as db:
        result = load_annual_csv(
            db, str(source), source_code="TEST_UNKNOWN_ISO3", source_name="Unknown country fixture",
            license="CC0", citation="Test fixture", disease="tuberculosis", measure="incidence",
            unit="per_100k", indicator_code="test-unknown-iso3", name_en="Unknown ISO3 test",
            country_col="iso3", year_col="year", value_col="value", country_kind="iso3",
        )
    assert result["rows"] == 1
    assert result["n_unmatched"] == 1
    assert "ZZZ" in result["unmatched_countries"]
