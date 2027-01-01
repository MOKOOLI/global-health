"""CSV export, citation text and data-freshness for the education / trust features."""
from __future__ import annotations

import csv
import io
from datetime import date, datetime

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from . import dataset
from . import surveillance as SV
from .config import settings
from .db import get_db
from .models import Country, Disease, EtlRun, Indicator, Observation, Source, SurveillanceSeries, SurveillanceWeekly

router = APIRouter(prefix="/api")


def _csv(rows: list[list], header: list[str], filename: str) -> Response:
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(header)
    w.writerows(rows)
    # UTF-8 BOM so Excel opens Persian/accented names correctly
    return Response("﻿" + buf.getvalue(), media_type="text/csv; charset=utf-8",
                    headers={"Content-Disposition": f'attachment; filename="{filename}"'})


@router.get("/export/indicator/{code}.csv")
def export_indicator(code: str, sex: str | None = None, age: str | None = None, db: Session = Depends(get_db)):
    ind = db.scalar(select(Indicator).where(Indicator.code == code))
    if ind is None:
        raise HTTPException(404, "Unknown indicator")
    src = ind.source
    ver = dataset.indicator_version(db, ind)
    rows = [r + [ind.code, ind.unit, src.name, src.license or "", ver, "synthetic-demo-data" if src.is_synthetic else ""]
            for r in dataset.indicator_csv_rows(db, ind, sex, age)]
    head = dataset.CSV_HEADER + ["indicator", "unit", "source", "source_license", "data_version", "flag"]
    resp = _csv(rows, head, f"{ind.code}.csv")
    resp.headers["X-Data-Version"] = ver
    return resp


@router.get("/datapackage/{code}.json")
def datapackage(code: str, db: Session = Depends(get_db)):
    ind = db.scalar(select(Indicator).where(Indicator.code == code))
    if ind is None:
        raise HTTPException(404, "Unknown indicator")
    return dataset.datapackage(db, ind, path=f"/api/export/indicator/{code}.csv")


@router.get("/export/surveillance/{slug}/{iso3}.csv")
def export_series(slug: str, iso3: str, db: Session = Depends(get_db)):
    d = db.scalar(select(Disease).where(Disease.slug == slug))
    L = SV.load_disease(db, d) if d else None
    sd = L.series.get(iso3.upper()) if L else None
    if sd is None:
        raise HTTPException(404, "No weekly series")
    rows = []
    for i, day in enumerate(sd.dates):
        rows.append([iso3.upper(), day.isoformat(), float(sd.raw[i]) if sd.raw is not None and sd.raw[i] == sd.raw[i] else "",
                     round(float(sd.base.expected[i]), 3), round(float(sd.base.upper[i]), 3), sd.source_code])
    return _csv(rows, ["iso3", "week_start", "reported", "expected_baseline", "upper_limit", "source"],
                f"{slug}-{iso3.upper()}-weekly.csv")


def _base() -> str:
    return settings.public_url.rstrip("/")


@router.get("/cite")
def cite(kind: str, key: str, lang: str = "en", db: Session = Depends(get_db)):
    """APA + BibTeX text. `kind` = indicator | surveillance; `key` = indicator code | disease slug."""
    today = date.today()
    if kind == "indicator":
        ind = db.scalar(select(Indicator).where(Indicator.code == key))
        if ind is None:
            raise HTTPException(404, "Unknown indicator")
        src = db.get(Source, ind.source_id)
        title, url = f"{ind.name_en} (data via Global Health Atlas)", f"{_base()}/en/disease/{key}"
        origin = f"{src.name}. {src.citation or ''}".strip()
        version = dataset.indicator_version(db, ind)
    elif kind == "surveillance":
        d = db.scalar(select(Disease).where(Disease.slug == key))
        if d is None:
            raise HTTPException(404, "Unknown disease")
        title, url = f"Early-warning signals for {d.name_en}", f"{_base()}/en/surveillance"
        origin = "Underlying weekly counts: see sources listed on the Data & API page."
        version = None
    else:
        raise HTTPException(422, "kind must be indicator or surveillance")
    year = today.year
    vtxt = f" Data version {version}." if version else ""
    apa = (f"Global Health Atlas. ({year}). {title}.{vtxt} Retrieved {today.strftime('%B %d, %Y')}, from {url}. "
           f"Original data: {origin}")
    bib_key = "gha" + str(year) + "".join(ch for ch in key if ch.isalnum())[:20]
    bib = (f"@misc{{{bib_key},\n  title        = {{{title}}},\n  author       = {{{{Global Health Atlas}}}},\n"
           f"  year         = {{{year}}},\n  version      = {{{version or ''}}},\n  url          = {{{url}}},\n  note         = {{Accessed {today.isoformat()}. "
           f"Original data: {origin}}}\n}}")
    return dict(apa=apa, bibtex=bib, url=url,
                notice="Cite the original data provider as well. This text is generated; check it against your journal's style.")


def _surveillance_source_code(job: str) -> str | None:
    return {
        "surv_jhu_covid": "JHU_CSSE",
        "surv_owid_mpox": "OWID_MPOX",
        "surv_who_covid": "WHO_COVID",
        "surv_delphi_fluview": "CDC_FLUVIEW",
        "surv_cdc_nndss": "CDC_NNDSS",
        "surv_csv": "CSV_WEEKLY",
    }.get(job)


def _feed_freshness_policy(job: str) -> tuple[str, int | None]:
    """Expected ingestion cadence, not the age of the underlying observations."""
    if job in {"who_don", "cdc_han"}:
        return "official_alert", 2
    if job == "who_gho":
        return "reference_indicators", 24 * 10
    if job.startswith("surv_") or job.startswith("live:"):
        return "surveillance", 24 * 10
    return "unclassified", None


def _observation_freshness(latest_observation, now: datetime, expected_hours: int | None,
                            source_code: str | None) -> tuple[int | None, str]:
    """Classify the age of the data itself, independently from the last ETL attempt."""
    if latest_observation is None:
        return None, "no_observations" if source_code else "not_applicable"
    age_days = (now.date() - latest_observation).days
    if age_days < 0:
        return age_days, "future_dated"
    if expected_hours is None:
        return age_days, "unclassified"
    return age_days, "stale" if age_days * 24 > expected_hours else "fresh"


@router.get("/health/sources")
def source_health(db: Session = Depends(get_db)):
    """Expose per-job ingestion freshness without implying that old observations are current."""
    jobs = db.execute(select(EtlRun.job, func.max(EtlRun.started_at)).group_by(EtlRun.job)).all()
    now = datetime.utcnow()
    out = []
    for job, _ in jobs:
        ok = db.scalar(select(EtlRun).where(EtlRun.job == job, EtlRun.status == "ok").order_by(EtlRun.id.desc()))
        bad = db.scalar(select(EtlRun).where(EtlRun.job == job, EtlRun.status == "failed").order_by(EtlRun.id.desc()))
        last = db.scalar(select(EtlRun).where(EtlRun.job == job).order_by(EtlRun.id.desc()))
        age_hours = round((now - ok.finished_at).total_seconds() / 3600, 1) if ok and ok.finished_at else None
        feed_class, expected_hours = _feed_freshness_policy(job)
        source_code = _surveillance_source_code(job)
        latest_observation = None
        if source_code:
            latest_observation = db.scalar(
                select(func.max(SurveillanceWeekly.week_start))
                .join(SurveillanceSeries, SurveillanceWeekly.series_id == SurveillanceSeries.id)
                .join(Source, SurveillanceSeries.source_id == Source.id)
                .where(Source.code == source_code)
            )
        observation_age_days, data_freshness = _observation_freshness(
            latest_observation, now, expected_hours, source_code
        )
        if not ok:
            state = "failed" if last and last.status == "failed" else "never_succeeded"
        elif last and last.status == "failed" and last.id > ok.id:
            state = "failed"
        elif expected_hours is None:
            state = "unclassified"
        elif age_hours is not None and age_hours > expected_hours:
            state = "stale"
        else:
            state = "fresh"
        out.append(dict(
            job=job, feed_class=feed_class, freshness_state=state,
            latest_observation_date=latest_observation.isoformat() if latest_observation else None,
            observation_age_days=observation_age_days,
            data_freshness_state=data_freshness,
            expected_interval_hours=expected_hours, last_status=last.status if last else "unknown",
            last_attempt=last.started_at.isoformat() if last and last.started_at else None,
            last_ok=ok.finished_at.isoformat() if ok and ok.finished_at else None,
            last_ok_rows=ok.rows_written if ok else None,
            last_failure=bad.finished_at.isoformat() if bad and bad.finished_at else None,
            last_failure_message=("Upstream ETL failure; internal details withheld.") if bad and (not ok or bad.id > ok.id) else None,
            age_hours=age_hours,
        ))
    return dict(jobs=sorted(out, key=lambda r: r["job"]), time=now.isoformat())


@router.get("/health/live")
def live():
    """Liveness probe: process is serving requests; independent of database state."""
    return {"status": "alive"}


@router.get("/health/ready")
def ready(db: Session = Depends(get_db)):
    """Readiness probe: the database answers."""
    from sqlalchemy import text

    try:
        db.execute(text("select 1"))
    except Exception:  # noqa: BLE001
        raise HTTPException(503, "database unavailable") from None
    return {"status": "ready"}
