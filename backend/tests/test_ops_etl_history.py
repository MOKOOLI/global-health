import json

from fastapi.testclient import TestClient
from sqlalchemy import select

from app.db import SessionLocal, init_db
from app.main import app
from app.models import EtlRun


def test_etl_history_is_bounded_filterable_and_sanitized():
    init_db()
    secret = "postgresql://operator:very-secret@db.example.invalid/prod"
    with SessionLocal() as db:
        record = EtlRun(
            job="test:secret-bearing-failure",
            status="failed",
            rows_written=0,
            message=json.dumps({
                "schema_version": 1,
                "fetched_rows": 10,
                "parsed_rows": 8,
                "rejected_rows": 2,
                "inserted_rows": 0,
                "updated_rows": 0,
                "skipped_rows": 2,
                "attempts": 3,
                "duration_ms": 123.4,
                "failure_category": "transport",
                "error_type": "RuntimeError",
                "error": secret,
            }),
        )
        db.add(record)
        db.commit()
        record_id = record.id

    with TestClient(app) as client:
        response = client.get("/api/ops/etl-runs", params={
            "limit": 5, "job": "test:secret-bearing-failure", "status": "failed",
        })
        assert response.status_code == 200
        payload = response.json()
        assert payload["count"] == 1
        row = payload["runs"][0]
        assert row["id"] == record_id
        assert row["metrics"]["fetched_rows"] == 10
        assert row["metrics"]["attempts"] == 3
        assert "error" not in row["metrics"]
        assert secret not in response.text

        source_health = client.get("/api/health/sources")
        assert source_health.status_code == 200
        assert secret not in source_health.text
        job = next(item for item in source_health.json()["jobs"] if item["job"] == "test:secret-bearing-failure")
        assert job["last_failure_message"] == "Upstream ETL failure; internal details withheld."

        assert client.get("/api/ops/etl-runs?limit=0").status_code == 422
        assert client.get("/api/ops/etl-runs?limit=101").status_code == 422
        assert client.get("/api/ops/etl-runs?status=unknown").status_code == 422


def test_etl_history_handles_legacy_free_text_without_echoing_it():
    init_db()
    marker = "secret legacy stack trace"
    with SessionLocal() as db:
        db.add(EtlRun(job="test:legacy-message", status="ok", rows_written=0, message=marker))
        db.commit()
    with TestClient(app) as client:
        response = client.get("/api/ops/etl-runs", params={"job": "test:legacy-message"})
        assert response.status_code == 200
        assert marker not in response.text
        assert response.json()["runs"][0]["metrics"] == {"legacy_message_present": True}


def test_provider_contract_inventory_is_offline_and_explicit_about_limits():
    with TestClient(app) as client:
        response = client.get("/api/ops/provider-contracts")
    assert response.status_code == 200
    payload = response.json()
    assert payload["contract_version"] == 1
    assert payload["network_probes"] is False
    assert payload["database_access"] is False
    assert payload["clinical_validation"] is False
    assert payload["summary"]["total"] == len(payload["feeds"])
    assert payload["summary"]["enabled"] + payload["summary"]["disabled"] == payload["summary"]["total"]
    feeds = {feed["name"]: feed for feed in payload["feeds"]}
    assert feeds["who-covid"]["format"] == "CSV"
    assert feeds["cdc-han"]["format"] == "HTML index and notice pages"
    assert feeds["cdc-nndss-measles"]["state"] == "disabled"
    assert any("clinical" in limit.lower() for limit in feeds["who-gho"]["known_limits"])
    assert "https://" not in response.text and "DATABASE_URL" not in response.text


def test_provider_contract_report_covers_all_supported_adapters_without_urls():
    from etl.contracts import CONTRACTS, provider_contract_report
    from etl.live import FEEDS

    import json
    report = provider_contract_report(json.loads(FEEDS.read_text(encoding="utf-8")))
    assert {row["kind"] for row in report["feeds"]} <= set(CONTRACTS)
    assert report["network_probes"] is False and report["database_access"] is False
    assert all("url" not in row and "source" not in row for row in report["feeds"])
    assert report["summary"]["total"] == report["summary"]["enabled"] + report["summary"]["disabled"]
