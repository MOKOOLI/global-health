"""Resilience telemetry, safe scenario exercises and protected event history."""
from __future__ import annotations

import asyncio
import hmac
import json
import os
import time
from datetime import datetime
from typing import Any

import httpx
from fastapi import APIRouter, Depends, Header, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from .db import get_db
from .models import ResilienceEvent

router = APIRouter(prefix="/api/resilience", tags=["resilience"])

# Fixed, operator-controlled targets only. Never accept arbitrary URLs from callers.
TARGETS = [
    ("web", "Global Health Atlas web", os.getenv("RESILIENCE_WEB_URL", "https://global-health-nu.vercel.app").rstrip("/")),
    ("api_edge", "Public API health", os.getenv("RESILIENCE_API_HEALTH_URL", "https://global-health-api.onrender.com/api/health").rstrip("/")),
]

class SimulationRequest(BaseModel):
    scenario: str = Field(min_length=2, max_length=40)
    notes: str | None = Field(default=None, max_length=500)

def _admin(authorization: str | None) -> None:
    expected = os.getenv("RESILIENCE_ADMIN_TOKEN", "")
    if not expected:
        raise HTTPException(503, "Resilience admin access is not configured")
    supplied = (authorization or "").removeprefix("Bearer ").strip()
    if not supplied or not hmac.compare_digest(supplied, expected):
        raise HTTPException(401, "Administrator authorization required")

def _record(db: Session, event_type: str, component: str, status: str, summary: str, details: dict[str, Any] | None = None) -> None:
    db.add(ResilienceEvent(event_type=event_type, component=component, status=status,
                           summary=summary[:500], details_json=json.dumps(details or {}, ensure_ascii=False)))
    db.commit()

async def _probe(client: httpx.AsyncClient, component: str, label: str, url: str) -> dict[str, Any]:
    started = time.perf_counter()
    try:
        response = await client.get(url, follow_redirects=True)
        latency = round((time.perf_counter() - started) * 1000)
        healthy = 200 <= response.status_code < 400
        return {"component": component, "label": label, "status": "healthy" if healthy else "degraded",
                "http_status": response.status_code, "latency_ms": latency, "checked_at": datetime.utcnow().isoformat() + "Z",
                "evidence": "external HTTP probe"}
    except (httpx.TimeoutException, httpx.RequestError) as exc:
        return {"component": component, "label": label, "status": "unknown", "http_status": None,
                "latency_ms": round((time.perf_counter() - started) * 1000), "checked_at": datetime.utcnow().isoformat() + "Z",
                "evidence": "probe failed; cause may be network, DNS, TLS or target", "error_type": type(exc).__name__}

@router.get("/live")
async def live_assessment(db: Session = Depends(get_db)):
    """On-demand external probes plus a real DB query. Results are timestamped, not uptime guarantees."""
    async with httpx.AsyncClient(timeout=httpx.Timeout(5.0, connect=3.0), headers={"User-Agent": "GlobalHealthAtlas-ResilienceProbe/1.0"}) as client:
        external = await asyncio.gather(*[_probe(client, *target) for target in TARGETS])
    database_ready = True
    db_started = time.perf_counter()
    try:
        db.execute(select(1))
        database = {"component": "database", "label": "Application database", "status": "healthy",
                    "http_status": None, "latency_ms": round((time.perf_counter() - db_started) * 1000), "checked_at": datetime.utcnow().isoformat() + "Z",
                    "evidence": "SQL SELECT 1 from this API instance"}
    except Exception as exc:  # noqa: BLE001
        database_ready = False
        db.rollback()
        database = {"component": "database", "label": "Application database", "status": "degraded",
                    "http_status": None, "latency_ms": round((time.perf_counter() - db_started) * 1000), "checked_at": datetime.utcnow().isoformat() + "Z",
                    "evidence": "database query failed", "error_type": type(exc).__name__}
    checks = [*external, database]
    overall = "degraded" if any(c["status"] == "degraded" for c in checks) else ("unknown" if any(c["status"] == "unknown" for c in checks) else "healthy")
    # Persist only state transitions, avoiding a row for every refresh. If DB is down,
    # return the live probe results without pretending that event persistence succeeded.
    persistence = "available" if database_ready else "unavailable"
    if database_ready:
        try:
            for check in checks:
                previous = db.scalar(select(ResilienceEvent).where(
                    ResilienceEvent.event_type == "probe_transition",
                    ResilienceEvent.component == check["component"]
                ).order_by(ResilienceEvent.id.desc()).limit(1))
                if previous is None or previous.status != check["status"]:
                    _record(db, "probe_transition", check["component"], check["status"],
                            f'{check["label"]}: {check["status"]}', {"evidence": check["evidence"], "http_status": check.get("http_status")})
        except Exception:  # noqa: BLE001
            db.rollback()
            persistence = "unavailable"
    return {"assessment": overall, "assessed_at": datetime.utcnow().isoformat() + "Z",
            "checks": checks, "event_persistence": persistence, "mode": "live_probe", "limitations": [
                "A failed probe is not proof of a provider outage; network, DNS, TLS and transient errors can cause unknown results.",
                "Vercel and Render are checked from the API runtime; this does not measure every user geography.",
                "Neon is assessed through a real query from this API instance; provider control-plane status is not queried.",
                "Backup restore integrity is not claimed by these probes."
            ]}

@router.post("/simulate")
def simulate_scenario(payload: SimulationRequest, authorization: str | None = Header(default=None), db: Session = Depends(get_db)):
    """Records a tabletop exercise only. It never disables services, changes data or invokes failover."""
    _admin(authorization)
    scenarios = {
        "database_outage": ("database", "Database unavailable", "Serve last verified static status, stop unsafe writes, restore only into an isolated recovery branch, validate row counts and checksums before cutover."),
        "api_outage": ("api", "API unavailable", "Keep static guidance and status page available; verify frontend fallback behavior; restore API from known-good deployment."),
        "feed_outage": ("data_feeds", "External data provider unavailable", "Retain last-known-good observations, label their retrieval time and stale state, and resume ETL idempotently after provider recovery."),
        "backup_restore": ("backup", "Backup recovery exercise", "Verify snapshot manifest and checksum, restore to an isolated database, compare schema and row counts, then record measured RPO/RTO. No production restore is performed."),
        "cloud_region": ("cloud_region", "Cloud region disruption", "Validate independent DNS/status access, identify provider dependencies, and execute documented recovery steps without changing production."),
    }
    if payload.scenario not in scenarios:
        raise HTTPException(422, "Unsupported scenario")
    component, title, plan = scenarios[payload.scenario]
    details = {"scenario": payload.scenario, "exercise_type": "tabletop_only", "plan": plan,
               "notes": payload.notes, "production_mutation": False}
    _record(db, "simulation", component, "simulated", title, details)
    return {"status": "simulated", "title": title, "exercise_type": "tabletop_only",
            "production_mutation": False, "response_plan": plan,
            "created_at": datetime.utcnow().isoformat() + "Z"}

@router.get("/events")
def resilience_events(limit: int = 50, authorization: str | None = Header(default=None), db: Session = Depends(get_db)):
    _admin(authorization)
    limit = max(1, min(limit, 200))
    rows = db.scalars(select(ResilienceEvent).order_by(ResilienceEvent.id.desc()).limit(limit)).all()
    return {"events": [{"id": row.id, "event_type": row.event_type, "component": row.component,
                        "status": row.status, "summary": row.summary, "details": json.loads(row.details_json or "{}"),
                        "created_at": row.created_at.isoformat() + "Z"} for row in rows]}
