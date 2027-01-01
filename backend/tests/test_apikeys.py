import os
import tempfile

os.environ.setdefault("DATABASE_URL", f"sqlite:///{tempfile.mkdtemp()}/keys.db")

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app import apikeys  # noqa: E402
from app.db import SessionLocal, init_db  # noqa: E402
from app.main import app, limiter, usage_meter  # noqa: E402


def test_limiter_window():
    L = apikeys.Limiter(window=60)
    assert [L.check("a", 3, now=t)[0] for t in (0, 1, 2, 3)] == [True, True, True, False]
    ok, rem, retry = L.check("a", 3, now=4)
    assert not ok and 50 <= retry <= 61
    assert L.check("a", 3, now=61)[0] is True      # first hit expired
    assert L.check("b", 3, now=4)[0] is True       # separate identity


@pytest.fixture()
def client():
    init_db()
    limiter.hits.clear()
    usage_meter.clear()
    apikeys.clear_cache()
    with TestClient(app) as c:
        yield c


def test_anonymous_gets_limit_headers_and_429(client):
    r = client.get("/api/licenses")
    assert r.status_code == 200 and r.headers["x-ratelimit-limit"] == str(apikeys.TIERS["anonymous"])
    for _ in range(apikeys.TIERS["anonymous"]):
        last = client.get("/api/licenses")
    assert last.status_code == 429 and "retry-after" in last.headers


def test_key_lifecycle(client):
    with SessionLocal() as db:
        key = apikeys.create_key(db, "me@example.org", "academic")
    r = client.get("/api/licenses", headers={"X-API-Key": key})
    assert r.status_code == 200 and r.headers["x-ratelimit-limit"] == str(apikeys.TIERS["academic"])
    assert client.get("/api/licenses", headers={"X-API-Key": "gha_bogus"}).status_code == 401
    # The first authenticated request populated the in-process tier cache.
    with SessionLocal() as db:
        assert apikeys.revoke_key(db, key[:8]) == 1
    # Revocation must invalidate that cache immediately; no manual cache flush.
    assert client.get("/api/licenses", headers={"X-API-Key": key}).status_code == 401


def test_key_stored_hashed_and_bad_tier_rejected():
    with SessionLocal() as db:
        with pytest.raises(ValueError):
            apikeys.create_key(db, "x", "anonymous")
        key = apikeys.create_key(db, "h@example.org")
        from sqlalchemy import select
        from app.models import ApiKey
        row = db.scalar(select(ApiKey).where(ApiKey.owner == "h@example.org"))
        assert row.key_hash != key and key not in row.key_hash


def test_licenses_register_is_honest(client):
    d = client.get("/api/licenses").json()
    gbd = next(s for s in d["sources"] if s["code"] == "IHME_GBD")
    assert gbd["commercial"] == "no_without_permission"
    assert all(s["verified"] is False for s in d["sources"])


def test_database_url_driver_normalised():
    from app.config import Settings

    assert Settings(database_url="postgres://u:p@h/db").database_url == "postgresql+psycopg://u:p@h/db"
    assert Settings(database_url="postgresql://u:p@h/db?sslmode=require").database_url.startswith("postgresql+psycopg://")
    assert Settings(database_url="sqlite:///x.db").database_url == "sqlite:///x.db"



def test_public_plan_catalogue_matches_real_limits_and_disclaims_billing():
    from app.plans import public_plan_catalogue

    catalogue = public_plan_catalogue()
    assert catalogue["billing_enabled"] is False
    assert catalogue["self_service_signup"] is False
    plans = {p["id"]: p for p in catalogue["plans"]}
    assert set(plans) == set(apikeys.TIERS)
    for name, limit in apikeys.TIERS.items():
        assert plans[name]["requests_per_minute"] == limit
    assert plans["academic"]["issuance"] == "operator_issued"
    assert plans["pro"]["commercial_status"] == "evaluation_only_no_billing"
    assert catalogue["pricing"] is None


def test_public_plans_endpoint_is_read_only_and_bilingual(client):
    response = client.get("/api/plans")
    assert response.status_code == 200
    payload = response.json()
    assert payload["billing_enabled"] is False
    assert payload["self_service_signup"] is False
    assert payload["currency"] is None
    assert payload["pricing"] is None
    assert payload["disclaimer"]["en"]
    assert payload["disclaimer"]["fa"]
    assert {plan["id"] for plan in payload["plans"]} == set(apikeys.TIERS)
    assert all(plan["label"]["en"] and plan["label"]["fa"] for plan in payload["plans"])
    assert all(plan["capabilities"] == ["public_read_api"] for plan in payload["plans"])


def test_usage_meter_records_aggregate_route_and_status_without_identity():
    from app.usage import UsageMeter

    now = [6000.0]
    meter = UsageMeter(retention_minutes=2, max_routes=2, clock=lambda: now[0])
    meter.record("academic", "GET", "/api/countries/{iso3}", 200)
    meter.record("academic", "GET", "/api/countries/{iso3}", 429)
    meter.record("invalid_key", "GET", "unmatched", 401)
    snapshot = meter.snapshot()

    assert snapshot["total_requests"] == 3
    assert snapshot["billing_evidence"] is False
    assert snapshot["storage"] == "process_memory_only"
    assert snapshot["by_tier"]["academic"]["success"] == 1
    assert snapshot["by_tier"]["academic"]["rate_limited"] == 1
    assert snapshot["by_tier"]["invalid_key"]["client_errors"] == 1
    assert "/api/countries/{iso3}" in snapshot["by_route_template"]
    rendered = str(snapshot).lower()
    assert "gha_" not in rendered
    assert "example.org" not in rendered
    assert "192.0.2." not in rendered


def test_usage_meter_expires_old_buckets_and_bounds_route_cardinality():
    from app.usage import UsageMeter

    now = [6000.0]
    meter = UsageMeter(retention_minutes=1, max_routes=1, clock=lambda: now[0])
    meter.record("free", "GET", "/api/first", 200)
    meter.record("free", "GET", "/api/second", 500)
    assert meter.snapshot()["total_requests"] == 2
    assert meter.snapshot()["by_route_template"]["other"] == 1

    now[0] += 61
    assert meter.snapshot()["total_requests"] == 0


def test_api_middleware_records_usage_without_exposing_metering_endpoint(client):
    response = client.get("/api/plans")
    assert response.status_code == 200
    snapshot = usage_meter.snapshot()
    assert snapshot["total_requests"] == 1
    assert snapshot["by_tier"]["anonymous"]["success"] == 1
    assert "/api/plans" in snapshot["by_route_template"]
    assert client.get("/api/usage").status_code == 404


def test_commercial_license_gate_fails_closed_for_every_current_source(client):
    payload = client.get("/api/licenses").json()
    assert payload["sources"]
    for source in payload["sources"]:
        assert source["commercial_eligible"] is False
        assert "terms_not_human_verified" in source["commercial_blockers"]
        assert "current_terms_url_missing" in source["commercial_blockers"]
        assert "reviewer_missing" in source["commercial_blockers"]
    assert next(s for s in payload["sources"] if s["code"] == "WORLD_BANK")["commercial"] == "yes"


def test_commercial_license_gate_requires_complete_human_review():
    from app.licenses import commercial_readiness

    candidate = {
        "verified": True,
        "commercial": "yes",
        "terms_url": "https://provider.example/terms",
        "reviewed_at": "2026-12-31",
        "reviewer": "legal-review",
    }
    assert commercial_readiness(candidate) == {
        "commercial_eligible": True,
        "commercial_blockers": [],
    }
    for field, value in [
        ("verified", False),
        ("commercial", "check"),
        ("terms_url", "http://provider.example/terms"),
        ("reviewed_at", "31-12-2026"),
        ("reviewer", "  "),
    ]:
        changed = {**candidate, field: value}
        result = commercial_readiness(changed)
        assert result["commercial_eligible"] is False
        assert result["commercial_blockers"]
