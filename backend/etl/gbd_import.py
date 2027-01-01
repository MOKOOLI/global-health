"""Import a CSV exported from the IHME GBD Results tool (https://vizhub.healthdata.org/gbd-results/).

This is the backbone for full "all countries x all diseases" coverage. IHME does not offer a
public bulk API, so the workflow is:

  1. In GBD Results choose: Measure = Incidence, Prevalence, Deaths, DALYs;
     Metric = Rate (and Number); Cause = the causes in catalogue.py; Location = countries;
     Age = All ages + Age-standardized; Sex = Both/Male/Female; Years = all.
  2. Download the CSV(s) (check IHME's current licence terms and cite them).
  3. python -m etl.run gbd path/to/file.csv

Expected columns: measure_name, location_name, sex_name, age_name, cause_name, metric_name,
year, val, upper, lower.
"""
from __future__ import annotations

import csv
import re
import unicodedata
from collections import defaultdict
from pathlib import Path

import pycountry
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Country, Disease
from etl.common import Run, get_or_create_source, upsert_indicator, upsert_observations

# GBD location names that differ from ISO names.
ALIASES = {
    "russia": "RUS", "iran": "IRN", "vietnam": "VNM", "south korea": "KOR", "north korea": "PRK",
    "turkey": "TUR", "turkiye": "TUR", "syria": "SYR", "laos": "LAO", "bolivia": "BOL",
    "venezuela": "VEN", "tanzania": "TZA", "moldova": "MDA", "brunei": "BRN", "cape verde": "CPV",
    "cote d'ivoire": "CIV", "the gambia": "GMB", "the bahamas": "BHS", "taiwan (province of china)": "TWN",
    "micronesia (federated states of)": "FSM", "congo": "COG", "democratic republic of the congo": "COD",
    "palestine": "PSE", "state of palestine": "PSE", "czechia": "CZE", "eswatini": "SWZ",
    "timor-leste": "TLS", "united states of america": "USA", "united kingdom": "GBR",
    "macedonia": "MKD", "north macedonia": "MKD", "kosovo": "XKX",
}

MEASURES = {
    "incidence": "incidence",
    "prevalence": "prevalence",
    "deaths": "deaths",
    "dalys": "daly",
    "dalys (disability-adjusted life years)": "daly",
}
SEX = {"both": "ALL", "male": "M", "female": "F"}


def _norm(s: str) -> str:
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9' ()-]+", "", s).strip()


def _build_country_lookup(db: Session) -> dict[str, str]:
    lookup: dict[str, str] = {}
    for c in db.scalars(select(Country)):
        lookup[_norm(c.name_en)] = c.iso3
    for pc in pycountry.countries:
        lookup.setdefault(_norm(pc.name), pc.alpha_3)
        if hasattr(pc, "official_name"):
            lookup.setdefault(_norm(pc.official_name), pc.alpha_3)
    lookup.update({k: v for k, v in ALIASES.items()})
    return lookup


def _age(name: str) -> str:
    n = name.strip().lower()
    if n in ("all ages", "all age"):
        return "ALL"
    if n.startswith("age-standardized") or n.startswith("age-standardised"):
        return "ASR"
    return re.sub(r"\s+", "", name)


def parse_gbd_csv(path: str, *, countries: dict[str, str], cause_to_disease: dict[str, Disease]):
    """Parse GBD rows defensively; malformed values never enter the persistence layer."""
    groups: dict[tuple, list[dict]] = defaultdict(list)
    skipped = defaultdict(int)
    seen: set[tuple] = set()
    fetched = parsed = 0
    with open(Path(path), newline="", encoding="utf-8-sig") as handle:
        reader = csv.DictReader(handle)
        required = {"cause_name", "location_name", "measure_name", "metric_name", "age_name",
                    "sex_name", "year", "val", "lower", "upper"}
        missing = sorted(required - set(reader.fieldnames or []))
        if missing:
            raise ValueError(f"GBD CSV missing required columns: {', '.join(missing)}")
        for row_number, row in enumerate(reader, start=2):
            fetched += 1
            disease = cause_to_disease.get(_norm(row.get("cause_name") or ""))
            if disease is None:
                skipped["unknown_cause"] += 1
                continue
            iso3 = countries.get(_norm(row.get("location_name") or ""))
            if iso3 is None:
                skipped["unknown_location"] += 1
                continue
            measure = MEASURES.get((row.get("measure_name") or "").strip().lower())
            if measure is None:
                skipped["unknown_measure"] += 1
                continue
            metric = (row.get("metric_name") or "").strip().lower()
            if metric == "rate":
                unit = "per_100k"
                if measure == "deaths":
                    measure = "mortality"
            elif metric == "number":
                unit = "count"
            elif metric == "percent":
                unit = "percent"
            else:
                skipped["unknown_metric"] += 1
                continue
            sex_label = (row.get("sex_name") or "").strip().lower()
            sex = SEX.get(sex_label)
            if sex is None:
                skipped["unknown_sex"] += 1
                continue
            try:
                year_float = float(row.get("year", ""))
                value = float(row.get("val", ""))
                low = float(row["lower"]) if row.get("lower") not in (None, "") else None
                high = float(row["upper"]) if row.get("upper") not in (None, "") else None
            except (TypeError, ValueError, OverflowError):
                skipped["invalid_numeric"] += 1
                continue
            import math
            if not math.isfinite(year_float) or not year_float.is_integer() or not 1800 <= year_float <= 2100:
                skipped["invalid_year"] += 1
                continue
            if not math.isfinite(value) or value < 0:
                skipped["invalid_value"] += 1
                continue
            if ((low is not None and (not math.isfinite(low) or low < 0))
                    or (high is not None and (not math.isfinite(high) or high < 0))
                    or (low is not None and high is not None and low > high)
                    or (low is not None and low > value)
                    or (high is not None and high < value)):
                skipped["invalid_interval"] += 1
                continue
            age = _age(row.get("age_name") or "")
            if not age or len(age) > 24:
                skipped["invalid_age"] += 1
                continue
            key = (disease.id, measure, unit, iso3, int(year_float), sex, age)
            if key in seen:
                skipped["duplicate_observation"] += 1
                continue
            seen.add(key)
            groups[(disease.id, disease.slug, measure, unit)].append(dict(
                country_iso3=iso3, year=int(year_float), sex=sex, age_group=age,
                value=value, low=low, high=high, data_quality="modeled",
            ))
            parsed += 1
    return groups, dict(skipped), fetched, parsed


def import_gbd_csv(db: Session, path: str) -> dict:
    diseases = list(db.scalars(select(Disease)))
    cause_to_disease = {}
    for disease in diseases:
        for cause in (disease.gbd_causes or "").split("|"):
            if cause:
                cause_to_disease[_norm(cause)] = disease
    countries = _build_country_lookup(db)
    groups, skipped, fetched, parsed = parse_gbd_csv(
        path, countries=countries, cause_to_disease=cause_to_disease
    )
    # Parse and validate the complete file before creating or changing any database rows.
    src = get_or_create_source(db, "GBD")
    loaded = inserted = updated = duplicates = unchanged = 0
    with Run(db, "gbd_import") as run:
        for (disease_id, slug, measure, unit), rows in groups.items():
            ind = upsert_indicator(
                db, f"gbd-{slug}-{measure}-{unit}", disease_id=disease_id, source_id=src.id,
                measure=measure, unit=unit,
                name_en=f"{slug.replace('-', ' ').title()} - {measure} ({unit.replace('_', ' ')}), GBD",
                higher_is_worse=True,
            )
            write_metrics = {}
            count = upsert_observations(db, ind.id, rows, metrics=write_metrics)
            loaded += count
            inserted += write_metrics.get("inserted_rows", 0)
            updated += write_metrics.get("updated_rows", 0)
            duplicates += write_metrics.get("duplicate_rows", 0)
            unchanged += write_metrics.get("unchanged_rows", 0)
            run.rows += count
        run.record(
            fetched_rows=fetched, parsed_rows=parsed,
            rejected_rows=sum(skipped.values()), inserted_rows=inserted,
            updated_rows=updated, duplicate_rows=duplicates, unchanged_rows=unchanged,
            skipped_rows=sum(skipped.values()),
        )
        db.commit()
    return {"indicators": len(groups), "rows": loaded, "inserted_rows": inserted,
            "updated_rows": updated, "unchanged_rows": unchanged, "skipped": skipped,
            "fetched_rows": fetched, "parsed_rows": parsed}
