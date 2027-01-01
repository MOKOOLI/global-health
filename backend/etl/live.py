"""Refresh all live feeds in one go. Designed for a scheduler (GitHub Actions cron, cron, n8n).

Each job is isolated: one failing feed never blocks the others, and every outcome (including network
errors that happen before a loader starts) is written to `etl_run`, so /api/health/sources and the site
show exactly which feed is stale. Exit code is 0 only if every enabled job succeeded.

Feeds are listed in etl/live_feeds.json. CDC NNDSS entries need a `label` and `geo` taken from
`python -m etl.run surv cdc-inspect`, so they ship disabled.
"""
from __future__ import annotations

import json
import time
from pathlib import Path

from sqlalchemy.orm import Session

from etl.common import Run, safe_diagnostic

FEEDS = Path(__file__).with_name("live_feeds.json")


def _dispatch(db: Session, feed: dict) -> dict:
    from etl import surveillance as S

    k = feed["kind"]
    if k == "who-gho":
        from etl.who_gho import load_who
        return load_who(db, feed.get("only"))
    if k in ("who-don", "cdc-han"):
        from etl.alerts import load_alerts, load_cdc_han
        return load_alerts(db) if k == "who-don" else load_cdc_han(db)
    if k == "owid-mpox":
        return S.load_owid_mpox(db, feed.get("source") or S.OWID_MPOX_URL)
    if k == "who-covid":
        return S.load_who_covid(db, feed.get("source") or S.WHO_COVID_URL)
    if k == "delphi-fluview":
        return S.load_delphi_fluview(db)
    if k == "cdc-nndss":
        return S.load_cdc_nndss(db, feed["disease"], feed["label"], feed["geo"], feed.get("dataset", "x9gk-5huc"))
    if k == "csv":
        return S.load_csv_weekly(db, feed["source"], feed["disease"], date_col=feed["date_col"],
                                 value_col=feed["value_col"], country_col=feed["country_col"],
                                 country_kind=feed.get("country_kind", "iso3"),
                                 cumulative=feed.get("cumulative", False), date_format=feed.get("date_format"))
    raise ValueError(f"unknown feed kind {k!r}")


def validate_feeds(feeds: object) -> list[dict]:
    """Validate the complete feed manifest before any network or database work."""
    if not isinstance(feeds, list):
        raise ValueError("feed manifest must be a JSON array")

    required_by_kind = {
        "who-gho": set(),
        "who-don": set(),
        "cdc-han": set(),
        "owid-mpox": set(),
        "who-covid": set(),
        "delphi-fluview": set(),
        "cdc-nndss": {"disease", "label", "geo"},
        "csv": {"source", "disease", "date_col", "value_col", "country_col"},
    }
    names: set[str] = set()
    validated: list[dict] = []
    for index, feed in enumerate(feeds):
        where = f"feed[{index}]"
        if not isinstance(feed, dict):
            raise ValueError(f"{where} must be an object")
        name, kind = feed.get("name"), feed.get("kind")
        if not isinstance(name, str) or not name.strip():
            raise ValueError(f"{where}.name must be a non-empty string")
        name = name.strip()
        feed = dict(feed)  # validation must not mutate the caller's parsed manifest
        feed["name"] = name
        if name in names:
            raise ValueError(f"duplicate feed name: {name!r}")
        names.add(name)
        if not isinstance(kind, str) or kind not in required_by_kind:
            raise ValueError(f"{where}.kind is unsupported: {kind!r}")
        enabled = feed.get("enabled", True)
        if not isinstance(enabled, bool):
            raise ValueError(f"{where}.enabled must be a boolean")
        missing = sorted(key for key in required_by_kind[kind] if key not in feed or feed[key] in (None, "", []))
        if enabled and missing:
            raise ValueError(f"{where} ({name}) is missing required fields: {', '.join(missing)}")
        if enabled and kind == "cdc-nndss":
            for key in ("disease", "label"):
                if not isinstance(feed.get(key), str) or not feed[key].strip():
                    raise ValueError(f"{where}.{key} must be a non-empty string")
        if enabled and kind == "csv":
            for key in ("source", "disease", "date_col", "value_col", "country_col"):
                if not isinstance(feed.get(key), str) or not feed[key].strip():
                    raise ValueError(f"{where}.{key} must be a non-empty string")
        if kind == "who-gho" and "only" in feed:
            if not isinstance(feed["only"], list) or not all(isinstance(value, str) and value.strip() for value in feed["only"]):
                raise ValueError(f"{where}.only must be an array of non-empty indicator strings")
        if kind == "cdc-nndss" and enabled:
            if not isinstance(feed.get("geo"), list) or not feed["geo"] or not all(
                isinstance(value, str) and value.strip() for value in feed["geo"]
            ):
                raise ValueError(f"{where}.geo must be a non-empty array of non-empty strings")
            values = [feed.get("label"), *feed["geo"]]
            if any(isinstance(v, str) and "FILL_ME" in v.upper() for v in values):
                raise ValueError(f"{where} ({name}) still contains FILL_ME placeholders")
        if kind == "csv" and enabled:
            if feed.get("country_kind", "iso3") not in ("iso3", "iso2", "name"):
                raise ValueError(f"{where}.country_kind must be iso3, iso2, or name")
            if "cumulative" in feed and not isinstance(feed["cumulative"], bool):
                raise ValueError(f"{where}.cumulative must be a boolean")
        validated.append(feed)
    return validated


def run_live(db: Session, only: list[str] | None = None, feeds_path: Path = FEEDS, retries: int = 2) -> dict:
    if isinstance(retries, bool) or not isinstance(retries, int) or retries < 0 or retries > 10:
        raise ValueError("retries must be an integer between 0 and 10")
    feeds = validate_feeds(json.loads(feeds_path.read_text()))
    if only is not None and (not isinstance(only, list) or not all(isinstance(item, str) for item in only)):
        raise ValueError("only must be a list of feed-name strings")
    available = {feed["name"].strip() for feed in feeds}
    normalized_only = [item.strip() for item in only] if only is not None else []
    if any(not item for item in normalized_only):
        raise ValueError("only feed names must not be blank")
    unknown = sorted(set(normalized_only) - available)
    if unknown:
        raise ValueError(f"unknown feed name(s): {', '.join(unknown)}")
    report = {}
    for feed in feeds:
        name = feed["name"]
        if normalized_only and name not in normalized_only:
            continue
        if not feed.get("enabled", True):
            report[name] = {"status": "disabled", "hint": feed.get("hint", "")}
            continue
        last_err = None
        feed_started = time.monotonic()
        attempts = 0
        for attempt in range(retries + 1):
            attempts += 1
            try:
                result = _dispatch(db, feed)
                elapsed_ms = round((time.monotonic() - feed_started) * 1000, 2)
                # A successful run that wrote zero rows is not proof that the provider was empty:
                # it may simply contain no new observations. Keep that distinction explicit.
                inserted = updated = unchanged = processed = None
                if isinstance(result, dict):
                    inserted = result.get("inserted_rows", result.get("inserted", result.get("added")))
                    updated = result.get("updated_rows")
                    unchanged = result.get("unchanged_rows")
                    processed = result.get("rows", result.get("rows_written"))
                if isinstance(inserted, int) and not isinstance(inserted, bool) and inserted > 0:
                    yield_state = "new_rows_inserted"
                elif isinstance(updated, int) and not isinstance(updated, bool) and updated > 0:
                    yield_state = "existing_rows_updated"
                elif isinstance(unchanged, int) and not isinstance(unchanged, bool) and unchanged > 0:
                    yield_state = "source_unchanged"
                elif inserted == 0 or (processed == 0) or (isinstance(result, dict) and result.get("added") == 0):
                    yield_state = "no_new_rows_written"
                else:
                    yield_state = "not_reported"
                report[name] = {
                    "status": "ok",
                    "result": result,
                    "attempts": attempts,
                    "duration_ms": elapsed_ms,
                    "yield_state": yield_state,
                    "yield_note": (
                        "No new rows were inserted; existing observations may have been unchanged or unmatched."
                        if yield_state == "no_new_rows_written" else None
                    ),
                }
                break
            except Exception as e:  # noqa: BLE001 - isolate every feed
                db.rollback()
                last_err = safe_diagnostic(f"{type(e).__name__}: {e}")
                if attempt < retries:
                    time.sleep(2 * (attempt + 1))
        else:
            failure_jobs = {"who-don": "who_don", "cdc-han": "cdc_han"}
            try:
                # Match the loader's success key so a newer failure cannot be hidden by an older success.
                with Run(db, failure_jobs.get(feed.get("kind"), f"live:{name}")) as failed_run:
                    failed_run.record(attempts=attempts)
                    raise RuntimeError(last_err)
            except RuntimeError:
                pass
            report[name] = {
                "status": "failed",
                "error": last_err,
                "attempts": attempts,
                "duration_ms": round((time.monotonic() - feed_started) * 1000, 2),
            }
    return report
