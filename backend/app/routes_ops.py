"""Read-only operations overview for maintainers.

This endpoint intentionally exposes aggregate health/freshness metadata only:
no secrets, database URLs, user identifiers, or write controls.
"""
from __future__ import annotations

from datetime import date, datetime, timedelta
import json
from pathlib import Path

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from .db import get_db
from .models import Country, Disease, EtlRun, Indicator, Observation, OutbreakAlert, Source, SurveillanceSeries, SurveillanceWeekly
from .routes_extra import source_health
from .routes_surv import _board_rows
from etl.contracts import provider_contract_report
from etl.live import FEEDS

router = APIRouter(prefix="/api/ops")


@router.get("/provider-contracts")
def provider_contracts():
    """Static provider adapter contract inventory; deliberately performs no DB or network I/O."""
    manifest = json.loads(Path(FEEDS).read_text(encoding="utf-8"))
    return provider_contract_report(manifest)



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
        "duration_ms", "failure_category", "error_type",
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


@router.get("/surveillance-sources")
def surveillance_source_health(db: Session = Depends(get_db)):
    """Per-provider surveillance coverage, gaps, provenance and freshness; read-only."""
    rows = db.execute(
        select(
            Source.id, Source.code, Source.name, Source.url, Source.license, Source.is_synthetic,
            SurveillanceSeries.id, SurveillanceSeries.country_iso3, Disease.slug,
            func.min(SurveillanceWeekly.week_start), func.max(SurveillanceWeekly.week_start),
            func.count(SurveillanceWeekly.id),
        )
        .select_from(Source)
        .outerjoin(SurveillanceSeries, SurveillanceSeries.source_id == Source.id)
        .outerjoin(Disease, Disease.id == SurveillanceSeries.disease_id)
        .outerjoin(SurveillanceWeekly, SurveillanceWeekly.series_id == SurveillanceSeries.id)
        .group_by(
            Source.id, Source.code, Source.name, Source.url, Source.license, Source.is_synthetic,
            SurveillanceSeries.id, SurveillanceSeries.country_iso3, Disease.slug,
        )
        .order_by(Source.code, SurveillanceSeries.country_iso3, Disease.slug)
    ).all()

    grouped: dict[int, dict] = {}
    series_ids = []
    for row in rows:
        (source_id, code, name, url, license_name, synthetic, series_id,
         country_iso3, disease_slug, first_week, last_week, count) = row
        item = grouped.setdefault(source_id, dict(
            code=code, name=name, url=url, license=license_name, is_synthetic=bool(synthetic),
            series={}, countries=set(), diseases=set(), observations=0,
            first_observation=None, latest_observation=None,
        ))
        if series_id is None:
            continue
        series_ids.append(series_id)
        item["series"][series_id] = dict(
            country=country_iso3, disease=disease_slug, first=first_week, last=last_week,
            observations=int(count or 0),
        )
        item["countries"].add(country_iso3)
        item["diseases"].add(disease_slug)
        item["observations"] += int(count or 0)
        if first_week is not None:
            item["first_observation"] = min(item["first_observation"], first_week) if item["first_observation"] else first_week
        if last_week is not None:
            item["latest_observation"] = max(item["latest_observation"], last_week) if item["latest_observation"] else last_week

    dates_by_series: dict[int, list[date]] = {series_id: [] for series_id in series_ids}
    if series_ids:
        for series_id, week_start in db.execute(
            select(SurveillanceWeekly.series_id, SurveillanceWeekly.week_start)
            .where(SurveillanceWeekly.series_id.in_(series_ids))
            .order_by(SurveillanceWeekly.series_id, SurveillanceWeekly.week_start)
        ):
            dates_by_series[series_id].append(week_start)

    source_to_job = {
        "JHU_CSSE": "surv_jhu_covid",
        "OWID_MPOX": "surv_owid_mpox",
        "WHO_COVID": "surv_who_covid",
        "CDC_FLUVIEW": "surv_delphi_fluview",
        "CDC_NNDSS": "surv_cdc_nndss",
        "CSV_WEEKLY": "surv_csv",
    }
    today = datetime.utcnow().date()
    result = []
    for source_id, item in grouped.items():
        observed_window = expected_window = 0
        eligible = 0
        reasons = {
            "synthetic_source": 0,
            "fewer_than_8_observed_weeks": 0,
            "coverage_below_70_percent": 0,
            "no_observations": 0,
        }
        series_with_gaps = max_gap_weeks = 0
        for series_id, series in item["series"].items():
            dates = dates_by_series.get(series_id, [])
            if not dates:
                reasons["no_observations"] += 1
                continue
            last = dates[-1]
            start = max(dates[0], last - timedelta(weeks=25))
            expected = ((last - start).days // 7) + 1
            recent = [d for d in dates if d >= start]
            observed = len(recent)
            expected_window += expected
            observed_window += observed
            present = set(recent)
            run_gap = local_max_gap = 0
            for offset in range(expected):
                week = start + timedelta(days=7 * offset)
                if week in present:
                    run_gap = 0
                else:
                    run_gap += 1
                    local_max_gap = max(local_max_gap, run_gap)
            if local_max_gap:
                series_with_gaps += 1
                max_gap_weeks = max(max_gap_weeks, local_max_gap)

            if item["is_synthetic"]:
                reasons["synthetic_source"] += 1
            elif observed < 8:
                reasons["fewer_than_8_observed_weeks"] += 1
            elif observed / expected < 0.70:
                reasons["coverage_below_70_percent"] += 1
            else:
                eligible += 1

        total_series = len(item["series"])
        ineligible = total_series - eligible
        if item["is_synthetic"]:
            quality_state = "synthetic"
        elif eligible == total_series and total_series:
            quality_state = "eligible"
        elif eligible:
            quality_state = "mixed"
        else:
            quality_state = "insufficient" if total_series else "no_observations"

        latest = item["latest_observation"]
        age_days = (today - latest).days if latest else None
        freshness = (
            "no_observations" if latest is None else
            "future_dated" if age_days < 0 else
            "stale" if age_days > 21 else "fresh"
        )
        job_name = source_to_job.get(item["code"])
        last_attempt = db.scalar(
            select(EtlRun).where(EtlRun.job == job_name).order_by(EtlRun.id.desc()).limit(1)
        ) if job_name else None
        last_success = db.scalar(
            select(EtlRun).where(EtlRun.job == job_name, EtlRun.status == "ok")
            .order_by(EtlRun.id.desc()).limit(1)
        ) if job_name else None

        result.append(dict(
            code=item["code"], name=item["name"], url=item["url"], license=item["license"],
            is_synthetic=item["is_synthetic"], source_quality_state=quality_state,
            data_freshness_state=freshness, latest_observation_date=latest.isoformat() if latest else None,
            first_observation_date=item["first_observation"].isoformat() if item["first_observation"] else None,
            observation_age_days=age_days, countries_count=len(item["countries"]),
            diseases_count=len(item["diseases"]), series_count=total_series,
            observations=item["observations"], observed_weeks=observed_window,
            expected_weeks=expected_window,
            trailing_coverage=round(observed_window / expected_window, 4) if expected_window else 0.0,
            eligible_series=eligible, ineligible_series=ineligible, exclusion_reasons=reasons,
            series_with_gaps=series_with_gaps, max_gap_weeks=max_gap_weeks,
            last_attempt_status=last_attempt.status if last_attempt else None,
            last_attempt_at=last_attempt.started_at.isoformat() if last_attempt and last_attempt.started_at else None,
            last_success_at=last_success.finished_at.isoformat() if last_success and last_success.finished_at else None,
        ))
    return dict(generated_at=datetime.utcnow().isoformat(timespec="seconds") + "Z", sources=result)
