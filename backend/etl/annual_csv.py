"""Generic loader for ANNUAL indicator CSVs (cancer registries, national statistics, GLOBOCAN-style exports...).

Nothing here assumes a particular provider's column layout: you name the columns. The source's licence and
citation are stored with the data and travel with every answer, export and snapshot.
"""
from __future__ import annotations

import csv
import io
import math
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Disease
from etl.common import Run, get_or_create_source, upsert_indicator, upsert_observations
import httpx

from etl.surveillance import _norm, country_lookup

SEX_DEFAULT = {"all": "ALL", "both": "ALL", "total": "ALL", "persons": "ALL", "male": "M", "m": "M", "men": "M", "1": "M",
               "female": "F", "f": "F", "women": "F", "2": "F", "0": "ALL"}


def _num(x: str) -> float | None:
    x = (x or "").strip().replace(",", "")
    if x in ("", "NA", "N/A", "-", "..", "null"):
        return None
    try:
        value = float(x)
    except ValueError:
        return None
    return value if math.isfinite(value) else None


def parse_annual_rows(text: str, *, country_col: str, year_col: str, value_col: str, country_kind: str = "iso3",
                      low_col: str | None = None, high_col: str | None = None, sex_col: str | None = None,
                      sex_map: dict[str, str] | None = None, filters: dict[str, str] | None = None,
                      lookup: dict | None = None, data_quality: str = "estimated", metrics: dict | None = None) -> tuple[list[dict], list[str]]:
    if country_kind not in ("iso3", "iso2", "name"):
        raise ValueError("country_kind must be iso3, iso2, or name")
    if data_quality not in ("reported", "estimated", "modeled"):
        raise ValueError("data_quality must be reported, estimated, or modeled")
    reader = csv.DictReader(io.StringIO(text.lstrip("﻿")))
    cols = reader.fieldnames or []
    for c in (country_col, year_col, value_col):
        if c not in cols:
            raise ValueError(f"column {c!r} not in file; columns are {cols}")
    rows, unmatched, seen = [], set(), set()
    counts = {"fetched_rows": 0, "parsed_rows": 0, "rejected_rows": 0, "skipped_rows": 0}
    smap = {**SEX_DEFAULT, **{k.lower(): v for k, v in (sex_map or {}).items()}}
    for r in reader:
        counts["fetched_rows"] += 1
        if filters and any((r.get(k) or "").strip() != v for k, v in filters.items()):
            counts["skipped_rows"] += 1
            continue
        key = (r[country_col] or "").strip()
        iso = (lookup or {}).get(_norm(key)) if country_kind == "name" else key.upper()
        if country_kind == "iso2":
            iso = (lookup or {}).get(key.upper())
        if not iso:
            unmatched.add(key)
            counts["rejected_rows"] += 1
            continue
        try:
            year_number = float(r[year_col])
            if not math.isfinite(year_number) or not year_number.is_integer():
                continue
            year = int(year_number)
        except (TypeError, ValueError):
            counts["rejected_rows"] += 1
            continue
        if not 1800 <= year <= 2100:
            counts["rejected_rows"] += 1
            continue
        val = _num(r[value_col])
        if val is None or val < 0:
            counts["rejected_rows"] += 1
            continue
        low = _num(r[low_col]) if low_col else None
        high = _num(r[high_col]) if high_col else None
        if ((low is not None and low < 0) or (high is not None and high < 0)
                or (low is not None and high is not None and low > high)
                or (low is not None and low > val) or (high is not None and high < val)):
            counts["rejected_rows"] += 1
            continue
        sex = "ALL"
        if sex_col:
            sex = smap.get((r.get(sex_col) or "").strip().lower(), "")
            if not sex:
                counts["rejected_rows"] += 1
                continue  # unknown sex label: skip rather than guess
        key_tuple = (iso, year, sex, "ALL")
        if key_tuple in seen:
            raise ValueError(f"duplicate annual observation key at row {reader.line_num}: {key_tuple}")
        seen.add(key_tuple)
        rows.append(dict(country_iso3=iso, year=year, sex=sex, age_group="ALL", value=val,
                         low=low, high=high, data_quality=data_quality))
        counts["parsed_rows"] += 1
    if metrics is not None:
        metrics.update(counts)
    return rows, sorted(unmatched)


def load_annual_csv(db: Session, path: str, *, source_code: str, source_name: str, license: str, citation: str,
                    disease: str, measure: str, unit: str, indicator_code: str, name_en: str, name_fa: str | None = None,
                    source_url: str | None = None, higher_is_worse: bool = True, age_standardized: bool = False, **cols) -> dict:
    d = db.scalar(select(Disease).where(Disease.slug == disease))
    if d is None:
        raise ValueError(f"unknown disease slug {disease!r}")
    if path.startswith(("http://", "https://")):
        response = httpx.get(path, timeout=120, follow_redirects=True)
        response.raise_for_status()
        text = response.text
    else:
        text = Path(path).read_text(encoding="utf-8-sig")
    kind = cols.get("country_kind", "iso3")
    lookup = None
    if kind in ("name", "iso2"):
        from app.models import Country
        lookup = country_lookup(db) if kind == "name" else {c.iso2.upper(): c.iso3 for c in db.scalars(select(Country)) if c.iso2}
    with Run(db, f"annual:{indicator_code}") as run:
        parse_metrics = {}
        rows, unmatched = parse_annual_rows(text, lookup=lookup, metrics=parse_metrics, **cols)
        from app.models import Country
        known_iso3 = set(db.scalars(select(Country.iso3)))
        unknown_iso3 = sorted({row["country_iso3"] for row in rows if row["country_iso3"] not in known_iso3})
        if unknown_iso3:
            rows = [row for row in rows if row["country_iso3"] in known_iso3]
            unmatched = sorted(set(unmatched) | set(unknown_iso3))
        src = get_or_create_source(db, source_code, name=source_name, url=source_url, license=license, citation=citation,
                                   is_synthetic=False)
        ind = upsert_indicator(db, indicator_code, disease_id=d.id, source_id=src.id, measure=measure, unit=unit,
                               name_en=name_en, name_fa=name_fa, higher_is_worse=higher_is_worse,
                               age_standardized=age_standardized)
        write_metrics = {}
        n = upsert_observations(db, ind.id, rows, metrics=write_metrics)
        run.rows = n
        run.record(
            fetched_rows=parse_metrics.get("fetched_rows"),
            parsed_rows=parse_metrics.get("parsed_rows"),
            rejected_rows=parse_metrics.get("rejected_rows", 0) + len(unknown_iso3),
            inserted_rows=write_metrics.get("inserted_rows", 0),
            updated_rows=write_metrics.get("updated_rows", 0),
            unchanged_rows=write_metrics.get("unchanged_rows", 0),
            duplicate_rows=write_metrics.get("duplicate_rows", 0),
            skipped_rows=parse_metrics.get("skipped_rows", 0),
            source_observed_at=str(max((row["year"] for row in rows), default="")) or None,
        )
    return dict(rows=n, indicator=indicator_code, unmatched_countries=unmatched[:30], n_unmatched=len(unmatched),
                fetched_rows=parse_metrics.get("fetched_rows", 0),
                rejected_rows=parse_metrics.get("rejected_rows", 0) + len(unknown_iso3),
                inserted_rows=write_metrics.get("inserted_rows", 0),
                updated_rows=write_metrics.get("updated_rows", 0))
