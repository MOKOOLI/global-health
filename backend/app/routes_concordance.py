"""Conservative cross-source alignment candidates.

This endpoint surfaces records sharing disease, measure, unit and demographic
strata. It deliberately does not claim semantic equivalence or calculate an
agreement score: indicator definitions still require curator review.
"""
from collections import defaultdict

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from .db import get_db
from .models import Disease, Indicator, Observation, Source

router = APIRouter(prefix="/api", tags=["cross-source concordance"])


@router.get("/concordance/candidates")
def concordance_candidates(
    country: str | None = Query(None, min_length=3, max_length=3),
    limit: int = Query(10000, ge=100, le=20000),
    db: Session = Depends(get_db),
):
    """Return possible cross-source alignments, not validated comparable estimates."""
    stmt = (
        select(
            Observation.country_iso3, Observation.year, Observation.sex,
            Observation.age_group, Observation.value, Observation.low,
            Observation.high, Observation.data_quality,
            Indicator.id.label("indicator_id"), Indicator.code.label("indicator_code"),
            Indicator.name_en.label("indicator_name"), Indicator.external_code,
            Indicator.measure, Indicator.unit, Indicator.age_standardized,
            Indicator.higher_is_worse, Indicator.disease_id,
            Disease.slug.label("disease_slug"), Disease.name_en.label("disease_name"),
            Source.code.label("source_code"), Source.name.label("source_name"),
            Source.url.label("source_url"), Source.license.label("source_license"),
            Source.citation.label("source_citation"),
        )
        .join(Indicator, Indicator.id == Observation.indicator_id)
        .join(Source, Source.id == Indicator.source_id)
        .join(Disease, Disease.id == Indicator.disease_id)
        .where(Source.is_synthetic.is_(False), Indicator.disease_id.is_not(None))
        .order_by(Observation.year.desc(), Observation.country_iso3, Source.code, Indicator.id)
        .limit(limit)
    )
    if country:
        stmt = stmt.where(Observation.country_iso3 == country.upper())

    rows = db.execute(stmt).mappings().all()
    groups = defaultdict(list)
    for row in rows:
        key = (
            row["disease_slug"], row["measure"], row["unit"],
            bool(row["age_standardized"]), row["country_iso3"], row["year"],
            row["sex"], row["age_group"],
        )
        groups[key].append(row)

    candidates = []
    for key, members in groups.items():
        # Keep distinct indicators even when they originate from the same provider.
        # Collapsing to one row per source would hide legitimate multi-indicator
        # candidates and make the result depend on database row ordering.
        by_indicator = {}
        for row in members:
            by_indicator.setdefault((row["source_code"], row["indicator_id"]), row)
        source_count = len({row["source_code"] for row in by_indicator.values()})
        if source_count < 2:
            continue
        first = members[0]
        candidates.append({
            "disease": {"slug": first["disease_slug"], "name": first["disease_name"]},
            "measure": first["measure"],
            "unit": first["unit"],
            "age_standardized": bool(first["age_standardized"]),
            "stratum": {
                "country_iso3": first["country_iso3"], "year": first["year"],
                "sex": first["sex"], "age_group": first["age_group"],
            },
            "sources": [
                {
                    "source_code": row["source_code"], "source_name": row["source_name"],
                    "source_url": row["source_url"], "source_license": row["source_license"],
                    "indicator_code": row["indicator_code"],
                    "indicator_name": row["indicator_name"],
                    "external_code": row["external_code"],
                    "higher_is_worse": row["higher_is_worse"],
                    "source_citation": row["source_citation"],
                    "value": row["value"], "low": row["low"], "high": row["high"],
                    "data_quality": row["data_quality"],
                }
                for row in sorted(by_indicator.values(), key=lambda item: (item["source_code"], item["indicator_id"]))
            ],
            "source_count": source_count,
            "alignment_basis": [
                "shared disease identifier", "shared measure", "identical unit",
                "same country and year", "same sex and age group",
                "same age-standardization flag",
            ],
            "requires_curator_confirmation": True,
        })

    candidates.sort(key=lambda item: (
        item["stratum"]["year"], item["source_count"], item["disease"]["slug"]
    ), reverse=True)
    return {
        "checked_groups": len(groups),
        "candidate_groups": len(candidates),
        "scanned_observations": len(rows),
        "scan_limit": limit,
        "truncated": len(rows) == limit,
        "candidates": candidates[:200],
        "interpretation": (
            "These are alignment candidates only. Shared disease, measure, unit and "
            "strata do not prove identical case definitions, population coverage, "
            "estimation methods or uncertainty methods. Do not interpret raw value "
            "differences as source error or scientific disagreement."
        ),
        "next_step": (
            "A curator must approve an explicit indicator crosswalk and document "
            "definition, denominator, population, method and conversion before "
            "formal concordance statistics are calculated."
        ),
    }
