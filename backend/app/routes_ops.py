"""Read-only operations overview for maintainers.

This endpoint intentionally exposes aggregate health/freshness metadata only:
no secrets, database URLs, user identifiers, or write controls.
"""
from __future__ import annotations

from datetime import datetime
import json

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from .db import get_db
from .models import Country, Disease, EtlRun, Indicator, Observation, OutbreakAlert, Source
from .routes_extra import source_health
from .routes_surv import _board_rows

router = APIRouter(prefix="/api/ops")


@router.get("/summary")
def operations_summary(lang: str = "en", db: Session = Depends(get_db)):
    """Aggregate service/data freshness plus review-needed surveillance signals."""
    counts = {
        "countries": db.scalar(select(func.count()).select_from(Country)) or 0,
        "diseases": db.scalar(select(func.count()).select_from(Disease)) or 0,
        "indicators": db.scalar(select(func.count()).select_from(Indicator)) or 0,
        "observations": db.scalar(select(func.count()).select_from(Observation)) or 0,
        "sources": db.scalar(select(func.count()).select_from(Source)) or 0,
        "outbreak_notices": db.scalar(select(func.count()).select_from(OutbreakAlert)) or 0,
    }
    jobs = source_health(db)["jobs"]
    board = _board_rows("fa" if lang == "fa" else "en", db)
    review_levels = {"watch", "single_country", "regional_outbreak", "multi_region_outbreak", "novel_spread", "pandemic_pattern"}
    signals = []
    for row in board:
        pattern = row.get("pattern") or {}
        level = pattern.get("level", "none")
        if level in review_levels:
            signals.append({
                "disease": row.get("name"),
                "slug": row.get("slug"),
                "level": level,
                "as_of": row.get("as_of"),
                "weeks_behind_today": row.get("weeks_behind_today"),
                "countries_to_review": len(row.get("top") or []),
                "note": "Statistical surveillance signal only; not an official outbreak declaration or clinical diagnosis.",
            })
    signals.sort(key=lambda x: (x["level"] == "watch", x["weeks_behind_today"] or 0))
    latest_run = db.scalar(select(EtlRun).order_by(EtlRun.id.desc()).limit(1))
    freshness_counts = {
        state: sum(1 for job in jobs if job.get("freshness_state") == state)
        for state in ("fresh", "stale", "failed", "never_succeeded", "unclassified")
    }
    data_freshness_counts = {
        state: sum(1 for job in jobs if job.get("data_freshness_state") == state)
        for state in ("fresh", "stale", "future_dated", "no_observations", "unclassified", "not_applicable")
    }
    synthetic_sources = db.scalar(select(func.count()).select_from(Source).where(Source.is_synthetic.is_(True))) or 0
    latest_failure = db.scalar(select(EtlRun).where(EtlRun.status == "failed").order_by(EtlRun.id.desc()).limit(1))
    try:
        db.execute(text("select 1"))
        database = "ready"
    except Exception:  # noqa: BLE001
        database = "unavailable"
    return {
        "generated_at": datetime.utcnow().isoformat(timespec="seconds") + "Z",
        "database": database,
        "counts": counts,
        "source_jobs": jobs,
        "source_freshness": freshness_counts,
        "observation_freshness": data_freshness_counts,
        "synthetic_sources": synthetic_sources,
        "latest_failure": ({
            "job": latest_failure.job,
            "finished_at": latest_failure.finished_at.isoformat() if latest_failure.finished_at else None,
            "failure_category": _etl_metrics(latest_failure).get("failure_category"),
            "error_type": _etl_metrics(latest_failure).get("error_type"),
            "message": "A recent ingestion job failed; internal exception details are withheld.",
        } if latest_failure else None),
        "signals_for_review": signals,
        "latest_etl": ({
            "job": latest_run.job,
            "status": latest_run.status,
            "started_at": latest_run.started_at.isoformat() if latest_run.started_at else None,
            "finished_at": latest_run.finished_at.isoformat() if latest_run.finished_at else None,
            "rows_written": latest_run.rows_written,
            "metrics": _etl_metrics(latest_run),
        } if latest_run else None),
        "safety_note": "Signals are exploratory statistical flags. Human review and source verification are required.",
    }



def _etl_metrics(record: EtlRun) -> dict:
    """Decode versioned ETL telemetry while tolerating legacy free-text messages."""
    if not record.message:
        return {}
    try:
        payload = json.loads(record.message)
    except (TypeError, ValueError):
        return {"legacy_message_present": True}
    if not isinstance(payload, dict) or payload.get("schema_version") != 1:
        return {"legacy_message_present": True}
    keys = (
        "fetched_rows", "parsed_rows", "rejected_rows", "inserted_rows",
        "updated_rows", "skipped_rows", "duplicate_rows", "unchanged_rows", "attempts", "source_observed_at",
        "retrieved_at", "duration_ms", "failure_category", "error_type",
    )
    return {key: payload.get(key) for key in keys if key in payload}


@router.get("/etl-runs")
def etl_runs(limit: int = Query(30, ge=1, le=100), job: str | None = None,
             status: str | None = Query(None, pattern="^(ok|failed|running)$"),
             db: Session = Depends(get_db)):
    """Recent ingestion executions with safe, structured metrics; no raw exception messages."""
    stmt = select(EtlRun).order_by(EtlRun.id.desc()).limit(limit)
    if job:
        stmt = stmt.where(EtlRun.job == job[:60])
    if status:
        stmt = stmt.where(EtlRun.status == status)
    rows = list(db.scalars(stmt))
    return {
        "runs": [{
            "id": row.id,
            "job": row.job,
            "status": row.status,
            "started_at": row.started_at.isoformat() if row.started_at else None,
            "finished_at": row.finished_at.isoformat() if row.finished_at else None,
            "rows_written": row.rows_written,
            "metrics": _etl_metrics(row),
        } for row in rows],
        "count": len(rows),
    }
