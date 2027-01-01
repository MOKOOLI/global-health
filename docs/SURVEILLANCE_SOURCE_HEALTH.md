# Surveillance source health

## Endpoint

`GET /api/ops/surveillance-sources`

This read-only operations endpoint reports source-level provenance and data coverage. It does not expose credentials, raw ETL exception messages, or write controls.

## Per-source metrics

- Provenance: provider metadata and the synthetic/demo flag.
- Scope: series, countries, diseases and observation counts.
- Observation dates: earliest and latest recorded week, plus age of the latest observation.
- Trailing coverage: observed weekly rows divided by expected weekly slots in each series' available trailing window (up to 26 weeks), aggregated across series.
- Quality eligibility: series need at least 8 observed weeks and at least 70% coverage; synthetic sources are always excluded.
- Gaps: number of series with at least one missing week in the trailing window and the longest consecutive missing-week run.
- Ingestion context: last attempt and last successful ETL timestamp for known provider-to-job mappings.

## Status interpretation

- `eligible`: every observed series passes the quality gate.
- `mixed`: at least one series passes and at least one does not.
- `insufficient`: no series passes.
- `synthetic`: provider is marked synthetic/demo.
- `no_observations`: provider has no weekly observations.

Observation freshness is independent from ingestion freshness. For weekly surveillance feeds, the current display classifies the latest observation as stale when it is more than 21 days old. A recent ETL run does not make old observations current.

## Limitations

The source-level coverage percentage is an aggregate across series and can conceal country-level variation. Always inspect eligible/ineligible series counts, gap metrics, and country/disease scope alongside the aggregate. The 8-week / 70% gate is an operational data-quality screen, not evidence of epidemiological validity, representativeness, or clinical accuracy.
