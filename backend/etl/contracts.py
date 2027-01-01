"""Offline, versioned contracts for configured public-data adapters.

This inventory describes parser/configuration expectations. It never contacts providers,
opens a database connection, or certifies epidemiological/clinical validity.
"""
from __future__ import annotations

from typing import Any

from etl.live import validate_feeds


CONTRACTS: dict[str, dict[str, Any]] = {
    "who-gho": {
        "provider": "World Health Organization · Global Health Observatory",
        "format": "WHO GHO JSON",
        "scope": "Annual country-level indicator observations",
        "runtime_checks": [
            "Official indicator name is checked against configured expected terms",
            "Rows are parsed and country identifiers are matched to the local ISO3 reference",
        ],
        "known_limits": [
            "A successful parse does not verify the indicator's epidemiological suitability",
            "No clinical validation is performed; indicator output must not be used as a standalone clinical decision rule",
            "Indicator definitions and historical revisions remain provider-controlled",
        ],
    },
    "who-don": {
        "provider": "World Health Organization · Disease Outbreak News",
        "format": "JSON collection",
        "scope": "Official outbreak-notice metadata and links",
        "runtime_checks": [
            "Collection items are read from the provider value array",
            "A usable title and notice path are required before import",
        ],
        "known_limits": [
            "Country and disease tagging is title-based and may be incomplete",
            "Notice inclusion is not an independent verification of event status",
        ],
    },
    "cdc-han": {
        "provider": "US Centers for Disease Control and Prevention · Health Alert Network",
        "format": "HTML index and notice pages",
        "scope": "Public HAN notice archive",
        "runtime_checks": [
            "Only matching CDC HAN notice links on cdc.gov are accepted",
            "A parsed notice title is required",
        ],
        "known_limits": [
            "Page markup changes can require parser maintenance",
            "Publication dates and summaries may be absent from provider pages",
        ],
    },
    "owid-mpox": {
        "provider": "Our World in Data",
        "format": "CSV",
        "scope": "Country-level reported mpox surveillance series",
        "runtime_checks": [
            "CSV parser validates its required provider columns",
            "Country codes and weekly dates are normalized before persistence",
        ],
        "known_limits": [
            "Provider revisions and reporting delays can change historical values",
            "Reported case counts are not equivalent to infection incidence",
        ],
    },
    "who-covid": {
        "provider": "World Health Organization",
        "format": "CSV",
        "scope": "Country-level reported COVID-19 cases",
        "runtime_checks": [
            "Date_reported, Country_code and New_cases columns are required",
            "Country codes are mapped to ISO3 and dates are grouped by epidemiological week",
        ],
        "known_limits": [
            "Reporting completeness and national testing practices vary",
            "Weekly aggregation does not remove reporting artefacts",
        ],
    },
    "delphi-fluview": {
        "provider": "Delphi Epidata · CDC FluView",
        "format": "JSON",
        "scope": "US national influenza-like-illness outpatient measure",
        "runtime_checks": [
            "Provider result must equal 1",
            "Epidata rows are parsed using epiweek and wili fields",
        ],
        "known_limits": [
            "This is a US national ILI percentage, not laboratory-confirmed influenza incidence",
            "The feed does not represent global influenza activity",
        ],
    },
    "cdc-nndss": {
        "provider": "US Centers for Disease Control and Prevention · NNDSS",
        "format": "Socrata JSON",
        "scope": "Configured disease and geography from the weekly NNDSS dataset",
        "runtime_checks": [
            "Required states, year, week, label and m1 fields are checked",
            "Disease label and geography must be explicitly configured",
        ],
        "known_limits": [
            "The adapter remains disabled until exact provider labels and geography values are reviewed",
            "Not-reported flags are excluded rather than interpreted as zero",
        ],
    },
    "csv": {
        "provider": "Configured external CSV provider",
        "format": "Configured CSV",
        "scope": "Configured weekly country-level disease series",
        "runtime_checks": [
            "Configured date, value and country columns must exist",
            "Country mapping, date parsing and numeric conversion are applied",
        ],
        "known_limits": [
            "Provider identity, licensing, methodology and source terms require separate review",
            "A valid CSV structure does not establish source quality or epidemiological validity",
        ],
    },
}


def provider_contract_report(feeds: object) -> dict[str, Any]:
    """Build a deterministic contract inventory from a manifest; offline and read-only."""
    validated = validate_feeds(feeds)
    rows = []
    for feed in validated:
        contract = CONTRACTS[feed["kind"]]
        enabled = feed.get("enabled", True)
        rows.append({
            "name": feed["name"],
            "kind": feed["kind"],
            "enabled": enabled,
            "state": "configured" if enabled else "disabled",
            "provider": contract["provider"],
            "format": contract["format"],
            "scope": contract["scope"],
            "runtime_checks": list(contract["runtime_checks"]),
            "known_limits": list(contract["known_limits"]),
        })
    return {
        "contract_version": 1,
        "generated_from": "etl/live_feeds.json",
        "network_probes": False,
        "database_access": False,
        "clinical_validation": False,
        "feeds": rows,
        "summary": {
            "total": len(rows),
            "enabled": sum(1 for row in rows if row["enabled"]),
            "disabled": sum(1 for row in rows if not row["enabled"]),
        },
        "interpretation": (
            "Configuration and parser contract inventory only. It does not certify provider uptime, "
            "data completeness, epidemiological validity, clinical accuracy, or legal licensing."
        ),
    }
