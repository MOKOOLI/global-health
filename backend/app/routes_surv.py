from __future__ import annotations

from datetime import date, datetime

import hmac

from fastapi import APIRouter, Depends, Header, HTTPException
from sqlalchemy import select
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from . import llm
from . import surveillance as SV
from .db import get_db
from .models import Country, Disease, SourceAlertAudit
from .config import settings

router = APIRouter(prefix="/api/surveillance")


def _parse_date(s: str | None) -> date | None:
    if not s:
        return None
    try:
        return date.fromisoformat(s)
    except ValueError:
        raise HTTPException(422, "as_of must be YYYY-MM-DD") from None


def _loaded(db: Session, slug: str) -> SV.Loaded:
    d = db.scalar(select(Disease).where(Disease.slug == slug))
    loaded = SV.load_disease(db, d) if d else None
    if loaded is None:
        raise HTTPException(404, f"No surveillance data for {slug!r}")
    return loaded


def _pattern_out(p: dict) -> dict:
    return {**p, "label": SV.PATTERNS[p["level"]]}


@router.get("/meta")
def meta():
    return dict(phases=SV.PHASES, patterns=SV.PATTERNS, pattern_note=SV.PATTERN_NOTE,
                pattern_rules=SV.PATTERN_RULES)


@router.get("/diseases")
def diseases(lang: str = "en", db: Session = Depends(get_db)):
    out = []
    for d in SV.diseases_with_series(db):
        L = SV.load_disease(db, d)
        if L is None:
            continue
        end = SV.dataset_as_of(L)
        out.append(dict(
            slug=d.slug, name=d.name_fa if lang == "fa" else d.name_en, n_countries=len(L.series),
            start=L.ds_start.isoformat() if L.ds_start else None, end=end.isoformat(),
            weeks_behind_today=SV.weeks_behind_today(end),
            sources=sorted({sd.source_code for sd in L.series.values()}),
        ))
    return out


_BOARD: dict[tuple, tuple[float, list]] = {}
import threading  # noqa: E402

_BOARD_LOCK = threading.Lock()
_BOARD_TTL = 300.0   # seconds; the underlying data change at most weekly


def _data_sig(db: Session) -> tuple:
    from sqlalchemy import func
    from .models import SurveillanceWeekly  # noqa: PLC0415
    return tuple(db.execute(select(func.count(), func.max(SurveillanceWeekly.week_start))).one())


@router.get("/board")
def board(lang: str = "en", db: Session = Depends(get_db)):
    """One row per disease: current multi-country pattern and the most urgent countries (cached 5 min per data signature)."""
    import time
    key = (lang, _data_sig(db))
    hit = _BOARD.get(key)
    if hit and time.time() - hit[0] < _BOARD_TTL:
        return hit[1]
    with _BOARD_LOCK:                      # one computation at a time: concurrent first hits must not all recompute
        hit = _BOARD.get(key)
        if hit and time.time() - hit[0] < _BOARD_TTL:
            return hit[1]
        rows = _board_rows(lang, db)
        if len(_BOARD) > 8:
            _BOARD.clear()
        _BOARD[key] = (time.time(), rows)
    return rows


def _board_rows(lang: str, db: Session) -> list:
    rows = []
    for d in SV.diseases_with_series(db):
        L = SV.load_disease(db, d)
        if L is None:
            continue
        end = SV.dataset_as_of(L)
        st = SV.statuses(L, end, lang)
        p = SV.pattern(st)
        top = sorted([r for r in st if not r["stale"] and r["score"] > 0], key=lambda r: -r["score"])[:5]
        rows.append(dict(
            slug=d.slug, name=d.name_fa if lang == "fa" else d.name_en, as_of=end.isoformat(),
            weeks_behind_today=SV.weeks_behind_today(end), pattern=_pattern_out(p),
            top=[dict(iso3=r["iso3"], name=r["name"], phase=r["phase"], trend=r["trend"], ratio=r["ratio"])
                 for r in top],
        ))
    order = {k: i for i, k in enumerate(["pandemic_pattern", "novel_spread", "multi_region_outbreak",
                                         "regional_outbreak", "single_country", "watch", "none"])}
    rows.sort(key=lambda r: order.get(r["pattern"]["level"], 9))
    return rows


@router.get("/{slug}/status")
def status(slug: str, as_of: str | None = None, lang: str = "en", db: Session = Depends(get_db)):
    """All countries' phase at `as_of` (default: newest data), plus the multi-country pattern."""
    L = _loaded(db, slug)
    end = SV.dataset_as_of(L)
    when = min(_parse_date(as_of) or end, end)
    st = SV.statuses(L, when, lang)
    num = {c.iso3: c.iso_numeric for c in db.scalars(select(Country))}
    for r in st:
        r["iso_numeric"] = num.get(r["iso3"])
    st.sort(key=lambda r: (-r["score"], r["name"]))
    return dict(
        disease=slug, as_of=when.isoformat(), dataset_start=L.ds_start.isoformat() if L.ds_start else None,
        dataset_end=end.isoformat(), weeks_behind_today=SV.weeks_behind_today(end),
        pattern=_pattern_out(SV.pattern(st)), rows=st,
        generation_interval=dict(mean=L.gi[0], sd=L.gi[1]) if L.gi else None,
    )


@router.get("/{slug}/sources")
def sources(slug: str, db: Session = Depends(get_db)):
    """Operational source profile: freshness, observed-point completeness and provenance."""
    L = _loaded(db, slug)
    return dict(
        disease=slug,
        as_of=SV.dataset_as_of(L).isoformat(),
        note=("Operational metadata only; not a scientific validity or source-reliability score."),
        sources=SV.source_profiles(L),
    )


@router.get("/{slug}/monitoring")
def monitoring(slug: str, db: Session = Depends(get_db)):
    """Operational source checks based on the current snapshot, excluding synthetic sources."""
    return dict(disease=slug, **SV.source_monitoring(_loaded(db, slug)))


@router.get("/{slug}/sources/readiness")
def source_readiness(slug: str, db: Session = Depends(get_db)):
    """Explainable operational readiness; not scientific source validation."""
    return dict(disease=slug, as_of=SV.dataset_as_of(_loaded(db, slug)).isoformat(),
                **SV.source_operational_readiness(_loaded(db, slug)))



@router.get("/{slug}/sources/alerts")
def source_alerts(slug: str, db: Session = Depends(get_db)):
    """Read-only, deterministic operational alerts derived from current checks and saved snapshots."""
    import hashlib

    loaded = _loaded(db, slug)
    monitoring_data = SV.source_monitoring(loaded)
    history_data = source_history(slug, 20, db)
    alerts = []

    def add_alert(source_code: str, source_name: str, code: str, severity: str,
                  message: str, evidence: dict, observed_at: str):
        stable = hashlib.sha256(
            f"{slug}:{source_code}:{code}:{observed_at}".encode("utf-8")
        ).hexdigest()[:16]
        alerts.append(dict(alert_id=stable, source_code=source_code, source_name=source_name,
            code=code, severity=severity, status="active", message=message,
            observed_at=observed_at, evidence=evidence))

    for source in monitoring_data["sources"]:
        for flag in source["flags"]:
            add_alert(source["code"], source["name"], flag["code"], flag["severity"],
                flag["message"], {"countries": source["countries"], "completeness": source["completeness"],
                "freshness_band": source["freshness_band"]}, monitoring_data["as_of"])

    for source in history_data["sources"]:
        if not source["has_baseline"] or not source["snapshots"]:
            continue
        latest = source["snapshots"][0]
        for change in source["changes"]:
            code = change["code"]
            if code == "country_coverage_change" and (change.get("delta") or 0) < 0:
                message = "Observed country coverage decreased compared with the previous successful snapshot."
            elif code == "completeness_change" and (change.get("delta") or 0) < 0:
                message = "Observed weekly-point completeness decreased compared with the previous successful snapshot."
            elif code == "source_metadata_changed":
                message = "Source URL, licence, citation or identity metadata changed since the previous snapshot."
            else:
                continue
            add_alert(source["code"], source["name"], code, change["severity"], message,
                {"delta": change.get("delta"), "countries": latest["countries"],
                 "completeness": latest["completeness"], "latest_observation": latest["latest_observation"]},
                latest["captured_at"])

    alerts.sort(key=lambda item: (item["severity"] != "warning", item["observed_at"]))
    if alerts:
        audit_rows = db.scalars(
            select(SourceAlertAudit).where(
                SourceAlertAudit.alert_id.in_([item["alert_id"] for item in alerts])
            ).order_by(SourceAlertAudit.created_at.desc())
        ).all()
        latest_by_alert = {}
        history_by_alert = {}
        for event in audit_rows:
            history_by_alert.setdefault(event.alert_id, []).append(dict(
                action=event.action, actor=event.actor, note=event.note,
                created_at=event.created_at.isoformat(),
            ))
            latest_by_alert.setdefault(event.alert_id, event)
        for item in alerts:
            latest = latest_by_alert.get(item["alert_id"])
            item["status"] = latest.action + "d" if latest and latest.action in ("acknowledge", "resolve") else "active"
            if latest and latest.action == "reopen":
                item["status"] = "active"
            item["last_action"] = history_by_alert.get(item["alert_id"], [None])[0]
            item["history"] = history_by_alert.get(item["alert_id"], [])
    else:
        audit_rows = []
    return dict(disease=slug, scope="read_only_operational_alerts",
        note=("Alerts are deterministic, read-only signals derived from the current source snapshot and persisted ETL comparisons. "
              "They are not outbreak alerts, scientific validity assessments, or proof of source failure. "
              "Acknowledgement and notification delivery are not implemented."),
        active_count=len(alerts), alerts=alerts)




class SourceAlertTransition(BaseModel):
    action: str = Field(pattern="^(acknowledge|resolve|reopen)$")
    actor: str = Field(default="admin", min_length=1, max_length=120)
    note: str | None = Field(default=None, max_length=500)


@router.post("/{slug}/sources/alerts/{alert_id}/lifecycle")
def transition_source_alert(
    slug: str, alert_id: str, payload: SourceAlertTransition,
    db: Session = Depends(get_db),
    admin_key: str | None = Header(default=None, alias="X-Source-Alert-Admin-Key"),
):
    """Append an authenticated, auditable alert lifecycle transition."""
    configured_key = settings.source_alert_admin_key
    if not configured_key:
        raise HTTPException(503, "Source alert lifecycle is disabled until SOURCE_ALERT_ADMIN_KEY is configured.")
    if not admin_key or not hmac.compare_digest(admin_key, configured_key):
        raise HTTPException(403, "Invalid source alert administrator key.")

    current = source_alerts(slug, db)
    match = next((item for item in current["alerts"] if item["alert_id"] == alert_id), None)
    if match is None:
        raise HTTPException(404, "Alert is not present in the current operational snapshot.")

    previous = db.scalar(
        select(SourceAlertAudit).where(SourceAlertAudit.alert_id == alert_id)
        .order_by(SourceAlertAudit.created_at.desc(), SourceAlertAudit.id.desc())
    )
    if payload.action == "acknowledge" and previous and previous.action == "resolve":
        raise HTTPException(409, "Resolved alerts must be reopened before acknowledgement.")
    if payload.action == "resolve" and previous and previous.action == "resolve":
        raise HTTPException(409, "Alert is already resolved.")
    if payload.action == "reopen" and (previous is None or previous.action != "resolve"):
        raise HTTPException(409, "Only a resolved alert can be reopened.")

    event = SourceAlertAudit(
        alert_id=alert_id, disease_slug=slug, source_code=match["source_code"],
        alert_code=match["code"], action=payload.action, actor=payload.actor.strip(),
        note=payload.note.strip() if payload.note else None,
    )
    db.add(event)
    db.commit()
    db.refresh(event)
    return dict(alert_id=alert_id, action=event.action, actor=event.actor,
                note=event.note, created_at=event.created_at.isoformat())




@router.get("/{slug}/sources/history")
def source_history(slug: str, limit: int = 20, db: Session = Depends(get_db)):
    """Compare persisted source snapshots; synthetic sources are intentionally omitted."""
    from app.models import SurveillanceSourceSnapshot, Source

    disease = db.scalar(select(Disease).where(Disease.slug == slug))
    if disease is None:
        raise HTTPException(404, f"No surveillance data for {slug!r}")
    limit = min(max(limit, 2), 100)
    rows = db.execute(
        select(SurveillanceSourceSnapshot, Source)
        .join(Source, Source.id == SurveillanceSourceSnapshot.source_id)
        .where(SurveillanceSourceSnapshot.disease_id == disease.id,
               SurveillanceSourceSnapshot.is_synthetic.is_(False))
        .order_by(SurveillanceSourceSnapshot.captured_at.desc())
    ).all()
    grouped = {}
    for snap, source in rows:
        grouped.setdefault(source.code, []).append((snap, source))
    history = []
    for code, entries in grouped.items():
        entries = entries[:limit]
        newest, source = entries[0]
        previous = entries[1][0] if len(entries) > 1 else None
        changes = []
        if previous is not None:
            country_delta = newest.country_count - previous.country_count
            if country_delta:
                changes.append(dict(code="country_coverage_change", delta=country_delta,
                                    severity="warning" if country_delta < 0 else "notice"))
            if newest.completeness is not None and previous.completeness is not None:
                delta = round(newest.completeness - previous.completeness, 4)
                if abs(delta) >= 0.05:
                    changes.append(dict(code="completeness_change", delta=delta,
                                        severity="warning" if delta < 0 else "notice"))
            if newest.metadata_fingerprint != previous.metadata_fingerprint:
                changes.append(dict(code="source_metadata_changed", severity="notice"))
        history.append(dict(
            code=code, name=source.name, snapshots=[
                dict(captured_at=s.captured_at.isoformat(), countries=s.country_count,
                     observed_points=s.observed_points, expected_points=s.expected_points,
                     completeness=s.completeness,
                     latest_observation=s.latest_observation.isoformat() if s.latest_observation else None)
                for s, _ in entries
            ], changes=changes, has_baseline=previous is not None,
        ))
    return dict(disease=slug, scope="persisted_snapshots",
                note="Changes compare the two most recent successful ETL snapshots; they are operational signals, not scientific validity or outbreak alerts.",
                sources=history)




@router.get("/{slug}/sources/observatory")
def source_observatory(slug: str, limit: int = 20, db: Session = Depends(get_db)):
    """Aggregate persisted source snapshots into an operational trend; synthetic sources are excluded."""
    history = source_history(slug, min(max(limit, 2), 100), db)
    buckets: dict[str, dict] = {}
    for source in history["sources"]:
        for snap in source["snapshots"]:
            day = snap["captured_at"][:10]
            bucket = buckets.setdefault(day, {
                "date": day, "sources_reporting": 0, "source_country_pairs": 0,
                "observed_points": 0, "expected_points": 0,
                "completeness_sum": 0.0, "completeness_n": 0,
            })
            bucket["sources_reporting"] += 1
            bucket["source_country_pairs"] += snap["countries"]
            bucket["observed_points"] += snap["observed_points"]
            bucket["expected_points"] += snap["expected_points"]
            if snap["completeness"] is not None:
                bucket["completeness_sum"] += snap["completeness"]
                bucket["completeness_n"] += 1
    timeline = []
    for day in sorted(buckets):
        item = buckets[day]
        n = item.pop("completeness_n")
        total = item.pop("completeness_sum")
        item["mean_completeness"] = round(total / n, 4) if n else None
        item["point_completeness"] = (
            round(item["observed_points"] / item["expected_points"], 4)
            if item["expected_points"] else None
        )
        timeline.append(item)
    return dict(
        disease=slug, scope="persisted_real_source_snapshots",
        note=("Aggregates successful ETL snapshots by capture date. Source-country pairs are not unique countries; "
              "coverage and completeness are operational observations, not scientific validity measures. "
              "Dates without snapshots are not interpolated."),
        snapshots=len(timeline), timeline=timeline,
    )


@router.get("/{slug}/series/{iso3}")
async def series(slug: str, iso3: str, as_of: str | None = None, forecast: bool = True, lang: str = "en",
                 narrate: bool = False, db: Session = Depends(get_db)):
    L = _loaded(db, slug)
    out = SV.series_detail(L, iso3.upper(), _parse_date(as_of), forecast, lang)
    if out is None:
        raise HTTPException(404, "No series for this country/date")
    out["smoothed"] = L.series[iso3.upper()].smoothed
    if narrate:
        out["narrative"] = await llm.narrate(out["findings"], lang)
    return out


@router.get("/{slug}/replay")
def replay(slug: str, db: Session = Depends(get_db)):
    """Back-test timeline: the pattern level each week using only the data known at that week."""
    L = _loaded(db, slug)
    return dict(disease=slug, timeline=SV.replay(L))


_FRAMES: dict[tuple, dict] = {}


@router.get("/{slug}/frames")
def frames(slug: str, step: int = 2, lang: str = "en", db: Session = Depends(get_db)):
    """Whole-history replay as compact frames for the animated map (cached per data signature)."""
    L = _loaded(db, slug)
    step = min(max(step, 1), 8)
    sig = (slug, step, len(L.series), SV.dataset_as_of(L))
    if sig not in _FRAMES:
        if len(_FRAMES) > 16:
            _FRAMES.clear()
        _FRAMES[sig] = SV.frames(L, step)
    f = _FRAMES[sig]
    meta = {c.iso3: c for c in db.scalars(select(Country).where(Country.iso3.in_(f["countries"])))}
    return dict(f, disease=slug,
                numeric=[meta[i].iso_numeric if i in meta else None for i in f["countries"]],
                names=[(meta[i].name_fa if lang == "fa" and meta[i].name_fa else meta[i].name_en) if i in meta else i
                       for i in f["countries"]])
