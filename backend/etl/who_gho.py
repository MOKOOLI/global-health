"""WHO Global Health Observatory (GHO) OData API loader.

API docs: https://www.who.int/data/gho/info/gho-odata-api
"""
from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Country, Disease
from etl.common import (
    Run,
    get_or_create_source,
    http_get_json,
    upsert_indicator,
    upsert_observations,
    with_retry,
)
from etl.indicators_config import WHO_INDICATORS

BASE = "https://ghoapi.azureedge.net/api"
SEX_MAP = {"SEX_BTSX": "ALL", "SEX_MLE": "M", "SEX_FMLE": "F"}


def discover(keyword: str) -> list[tuple[str, str]]:
    """List GHO indicators whose name contains `keyword` (use to find/verify codes)."""
    kw = keyword.replace("'", "''")
    data = http_get_json(f"{BASE}/Indicator", {"$filter": f"contains(IndicatorName,'{kw}')"})
    return [(i["IndicatorCode"], i["IndicatorName"]) for i in data.get("value", [])]


def official_name(code: str) -> str | None:
    data = http_get_json(f"{BASE}/Indicator", {"$filter": f"IndicatorCode eq '{code}'"})
    vals = data.get("value", [])
    return vals[0]["IndicatorName"] if vals else None


def fetch_rows(code: str) -> list[dict]:
    """All country-level rows for an indicator, following OData paging."""
    url, params, out = f"{BASE}/{code}", {"$filter": "SpatialDimType eq 'COUNTRY'"}, []
    while url:
        data = http_get_json(url, params)
        out.extend(data.get("value", []))
        url, params = data.get("@odata.nextLink"), None
    return out


def parse_rows(raw: list[dict], quality: str, dim2: str | None = None) -> list[dict]:
    """Parse country-year GHO rows without coercing malformed dimensions or numeric values."""
    import math
    import re

    rows = []
    for r in raw:
        if r.get("TimeDimType") != "YEAR" or r.get("NumericValue") is None:
            continue
        dim1 = r.get("Dim1")
        if dim1 is not None and dim1 not in SEX_MAP:
            continue
        if r.get("Dim3"):
            continue
        if dim2 is None:
            if r.get("Dim2"):
                continue
        elif r.get("Dim2") != dim2:
            continue
        iso3 = r.get("SpatialDim")
        if not isinstance(iso3, str) or not re.fullmatch(r"[A-Z]{3}", iso3):
            continue
        try:
            year_number = float(r.get("TimeDim"))
            value = float(r["NumericValue"])
            low = float(r["Low"]) if r.get("Low") not in (None, "") else None
            high = float(r["High"]) if r.get("High") not in (None, "") else None
        except (TypeError, ValueError, OverflowError):
            continue
        if not math.isfinite(year_number) or not year_number.is_integer() or not 1800 <= year_number <= 2100:
            continue
        if not math.isfinite(value):
            continue
        if ((low is not None and not math.isfinite(low))
                or (high is not None and not math.isfinite(high))
                or (low is not None and high is not None and low > high)
                or (low is not None and low > value)
                or (high is not None and high < value)):
            continue
        rows.append(dict(
            country_iso3=iso3,
            year=int(year_number),
            sex=SEX_MAP.get(dim1, "ALL"),
            age_group="ALL",
            value=value,
            low=low,
            high=high,
            data_quality=quality,
        ))
    return rows


def load_who(db: Session, only: str | None = None) -> dict:
    src = get_or_create_source(db, "WHO_GHO")
    countries = {c for c in db.scalars(select(Country.iso3))}
    diseases = {d.slug: d for d in db.scalars(select(Disease))}
    report: dict = {"loaded": [], "skipped": []}
    fetched_rows = parsed_rows = rejected_rows = inserted_rows = updated_rows = duplicate_rows = unchanged_rows = 0
    latest_observation_year = None

    with Run(db, "who_gho") as run:
        for cfg in WHO_INDICATORS:
            if only and only not in (cfg["slug"], cfg["disease"]):
                continue
            code = cfg["code"]
            name = official_name(code)
            if name is None or not all(k.lower() in name.lower() for k in cfg["expect"]):
                report["skipped"].append(
                    dict(slug=cfg["slug"], code=code, reason=f"name mismatch: {name!r}")
                )
                continue
            disease = diseases.get(cfg["disease"]) if cfg["disease"] else None
            raw_rows = fetch_rows(code)
            fetched_rows += len(raw_rows)
            parsed_all = parse_rows(raw_rows, cfg["quality"], cfg.get("dim2"))
            rows = [r for r in parsed_all if r["country_iso3"] in countries]
            parsed_rows += len(rows)
            rejected_rows += len(raw_rows) - len(rows)
            if rows:
                latest_observation_year = max(
                    latest_observation_year or 0, max(row["year"] for row in rows)
                )

            def write(cfg=cfg, code=code, name=name, disease=disease, rows=rows):
                ind = upsert_indicator(
                    db,
                    cfg["slug"],
                    disease_id=disease.id if disease else None,
                    source_id=src.id,
                    measure=cfg["measure"],
                    unit=cfg["unit"],
                    name_en=cfg["name_en"],
                    name_fa=cfg.get("name_fa"),
                    external_code=code,
                    external_name=name,
                    higher_is_worse=cfg.get("higher_is_worse", True),
                )
                db.commit()
                write_metrics = {}
                count = upsert_observations(db, ind.id, rows, metrics=write_metrics)
                return count, write_metrics

            n, write_metrics = with_retry(db, write)
            inserted_rows += write_metrics.get("inserted_rows", 0)
            updated_rows += write_metrics.get("updated_rows", 0)
            duplicate_rows += write_metrics.get("duplicate_rows", 0)
            unchanged_rows += write_metrics.get("unchanged_rows", 0)
            run.rows += n
            report["loaded"].append(dict(slug=cfg["slug"], code=code, rows=n))
            db.commit()
        report.update(
            rows=run.rows,
            inserted_rows=inserted_rows,
            updated_rows=updated_rows,
            duplicate_rows=duplicate_rows,
            unchanged_rows=unchanged_rows,
            rejected_rows=rejected_rows,
        )
        run.record(
            fetched_rows=fetched_rows,
            parsed_rows=parsed_rows,
            rejected_rows=rejected_rows,
            inserted_rows=inserted_rows,
            updated_rows=updated_rows,
            duplicate_rows=duplicate_rows,
            unchanged_rows=unchanged_rows,
            skipped_rows=len(report["skipped"]),
            source_observed_at=str(latest_observation_year) if latest_observation_year else None,
        )
    return report
