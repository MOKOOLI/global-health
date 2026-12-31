from __future__ import annotations

import time
from datetime import datetime
from typing import Iterable

import httpx
from sqlalchemy import insert, select
from sqlalchemy.orm import Session

from app.models import EtlRun, Indicator, Observation, Source

USER_AGENT = "global-health-atlas/0.1 (open humanitarian project)"


def http_get_json(url: str, params: dict | None = None, retries: int = 3, timeout: float = 90.0):
    last: Exception | None = None
    for attempt in range(retries):
        try:
            r = httpx.get(
                url,
                params=params,
                timeout=timeout,
                headers={"User-Agent": USER_AGENT, "Accept": "application/json"},
                follow_redirects=True,
            )
            r.raise_for_status()
            return r.json()
        except Exception as e:  # noqa: BLE001 - network layer, retry any
            last = e
            time.sleep(1.5 * (attempt + 1))
    raise RuntimeError(f"GET {url} failed after {retries} attempts: {last}")


def get_or_create_source(db: Session, code: str, **fields) -> Source:
    src = db.scalar(select(Source).where(Source.code == code))
    if src is None:
        src = Source(code=code, **fields)
        db.add(src)
        db.flush()
    else:
        for k, v in fields.items():
            setattr(src, k, v)
    return src


def upsert_indicator(db: Session, code: str, **fields) -> Indicator:
    ind = db.scalar(select(Indicator).where(Indicator.code == code))
    if ind is None:
        ind = Indicator(code=code, **fields)
        db.add(ind)
        db.flush()
    else:
        for k, v in fields.items():
            setattr(ind, k, v)
    return ind


def upsert_observations(db: Session, indicator_id: int, rows: Iterable[dict],
                        metrics: dict | None = None) -> int:
    """Idempotently upsert observations and optionally expose measured row counts.

    Duplicate keys in one provider payload are collapsed deterministically (last row wins)
    instead of causing an attribute error or violating the unique constraint.
    """
    existing = {
        (o.country_iso3, o.year, o.sex, o.age_group): o
        for o in db.scalars(select(Observation).where(Observation.indicator_id == indicator_id))
    }
    now = datetime.utcnow()
    new_rows: dict[tuple, dict] = {}
    seen_keys: set[tuple] = set()
    updated = inserted = duplicates = accepted = 0
    for r in rows:
        key = (r["country_iso3"], r["year"], r.get("sex", "ALL"), r.get("age_group", "ALL"))
        repeated = key in seen_keys
        if repeated:
            duplicates += 1
        seen_keys.add(key)
        if key in new_rows:
            new_rows[key].update(value=r["value"], low=r.get("low"), high=r.get("high"),
                                 data_quality=r.get("data_quality", "estimated"), retrieved_at=now)
            continue
        o = existing.get(key)
        if o is not None:
            o.value, o.low, o.high = r["value"], r.get("low"), r.get("high")
            o.data_quality, o.retrieved_at = r.get("data_quality", "estimated"), now
            if not repeated:
                updated += 1
                accepted += 1
        else:
            new_rows[key] = dict(
                indicator_id=indicator_id, country_iso3=key[0], year=key[1], sex=key[2], age_group=key[3],
                value=r["value"], low=r.get("low"), high=r.get("high"),
                data_quality=r.get("data_quality", "estimated"), retrieved_at=now,
            )
            inserted += 1
            accepted += 1
    table = Observation.__table__
    values = list(new_rows.values())
    for i in range(0, len(values), 500):
        db.execute(insert(table).values(values[i:i + 500]))
        db.commit()
    db.flush()
    if metrics is not None:
        metrics["inserted_rows"] = metrics.get("inserted_rows", 0) + inserted
        metrics["updated_rows"] = metrics.get("updated_rows", 0) + updated
        metrics["duplicate_rows"] = metrics.get("duplicate_rows", 0) + duplicates
    return accepted


def with_retry(db: Session, fn, tries: int = 4):
    """Run fn(); if the database connection was dropped (e.g. a serverless Postgres that scaled to zero while we were
    downloading), roll back, throw away the pooled connections and try again. fn must be safe to repeat (our loaders are idempotent)."""
    import time

    from sqlalchemy.exc import DBAPIError, OperationalError

    from app.db import engine

    for attempt in range(1, tries + 1):
        try:
            return fn()
        except (OperationalError, DBAPIError) as e:
            if attempt == tries or not (isinstance(e, OperationalError) or getattr(e, "connection_invalidated", False)):
                raise
            db.rollback()
            engine.dispose()
            time.sleep(2 * attempt)


class Run:
    """Persist a structured, backwards-compatible ETL execution record.

    Existing columns are retained: operational metrics live in JSON in message,
    so this observability layer does not require a risky production schema change.
    """

    def __init__(self, db: Session, job: str):
        self.db, self.job = db, job
        self.rec = EtlRun(job=job)
        self.rows = 0
        self.metrics: dict = {
            "schema_version": 1,
            "fetched_rows": None,
            "parsed_rows": None,
            "rejected_rows": 0,
            "inserted_rows": 0,
            "updated_rows": 0,
            "skipped_rows": 0,
            "duplicate_rows": 0,
            "unchanged_rows": 0,
            "attempts": 1,
            "source_observed_at": None,
        }
        self._started = 0.0

    def record(self, **values) -> None:
        """Validate measured connector metrics before they enter the persisted JSON contract."""
        import math

        count_fields = {
            "fetched_rows", "parsed_rows", "rejected_rows", "inserted_rows",
            "updated_rows", "skipped_rows", "duplicate_rows",
        }
        text_fields = {"source_observed_at", "retrieved_at", "error_type"}
        allowed = set(self.metrics) - {"schema_version", "failure_category"}
        for key, value in values.items():
            if key not in allowed:
                raise ValueError(f"unsupported ETL metric: {key}")
            if key in count_fields and value is not None:
                if isinstance(value, bool) or not isinstance(value, int) or value < 0:
                    raise ValueError(f"{key} must be a non-negative integer or None")
            elif key == "attempts":
                if isinstance(value, bool) or not isinstance(value, int) or value < 1:
                    raise ValueError("attempts must be a positive integer")
            elif key == "duration_ms":
                if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or value < 0:
                    raise ValueError("duration_ms must be a finite non-negative number")
            elif key in text_fields and value is not None and not isinstance(value, str):
                raise ValueError(f"{key} must be a string or None")
            self.metrics[key] = value

    def __enter__(self):
        from time import monotonic

        self._started = monotonic()
        self.db.add(self.rec)
        self.db.commit()
        return self

    def __exit__(self, exc_type, exc, tb):
        import json
        from datetime import timezone
        from time import monotonic

        if exc:
            self.db.rollback()
        self.rec.finished_at = datetime.utcnow()
        self.rec.rows_written = self.rows
        self.rec.status = "failed" if exc_type else "ok"
        self.metrics["duration_ms"] = round((monotonic() - self._started) * 1000, 2)
        self.metrics["retrieved_at"] = self.rec.started_at.replace(tzinfo=timezone.utc).isoformat()
        if exc:
            message = str(exc)
            lower = message.lower()
            if any(token in lower for token in ("http", "timeout", "connection", "network", "dns")):
                category = "transport"
            elif any(token in lower for token in ("database", "sql", "integrity", "constraint")):
                category = "database"
            elif any(token in lower for token in ("column", "parse", "schema", "invalid")):
                category = "schema_or_parse"
            else:
                category = "processing"
            self.metrics["failure_category"] = category
            self.metrics["error_type"] = type(exc).__name__
            self.metrics["error"] = message[:1200]
        else:
            self.metrics["failure_category"] = None
        self.rec.message = json.dumps(self.metrics, ensure_ascii=False, default=str)
        self.db.add(self.rec)
        self.db.commit()
        return False
