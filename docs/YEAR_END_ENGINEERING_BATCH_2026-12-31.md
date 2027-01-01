# Year-end engineering batch — 31 December 2026

This batch extends the isolated comprehensive-hardening PR. It does not deploy or migrate production.

## Verified CI baseline before this batch
Commit `55c3079` passed the full backend and frontend CI jobs on 31 December 2026. Subsequent work is explicitly tracked separately until CI completes on the new head.

## Implemented in this batch

### GBD import correctness
- Split CSV parsing from persistence into a deterministic, testable parser.
- Validate required provider columns before reading records.
- Reject non-integer/out-of-range years, non-finite/negative values, malformed numeric values, invalid confidence intervals, unknown sex strata and age groups that exceed the database width.
- Reject unknown causes, locations, measures and metrics with reason-specific counters.
- Detect duplicate country/year/sex/age/measure/unit strata before persistence; no silent double counting.
- Keep recognized Both/Male/Female strata distinct; never silently coerce an unknown sex label to Both.
- Persist fetched/parsed/rejected/skipped/inserted/updated/unchanged/duplicate counts.

### Observation upsert semantics
- Collapse duplicate keys deterministically with last-row-wins semantics.
- Distinguish true data changes from unchanged observations.
- Refresh retrieval timestamps without inflating updated-row counts.
- Return unique accepted observation count and expose separate insert/update/unchanged/duplicate metrics.

### Annual CSV ingestion
- Track fetched, parsed, rejected and filtered rows.
- Record insert/update/unchanged/duplicate metrics and latest observed year.
- Require successful HTTP status before parsing remote CSV content.
- Read local files with UTF-8 BOM support.
- Preserve existing public parser return shape for backwards compatibility.

### Operations UI and API
- Bilingual operations table now displays fetched, parsed, inserted, updated, unchanged, rejected, duplicate and skipped counts.
- ETL history endpoint remains bounded, filterable and sanitized.
- Source-health output uses a generic failure explanation instead of exposing raw exception text.

## Test matrix
The GBD parser adds exactly 432 parameterized invalid-record cases across six independent classes:
1. 72 out-of-range years.
2. 72 negative values.
3. 72 lower confidence bounds above the point estimate.
4. 72 upper confidence bounds below the point estimate.
5. 72 unrecognized sex labels.
6. 72 unrecognized metric labels.

Additional tests cover valid GBD rows, duplicate strata, malformed numeric values, missing columns, long age labels, known sex strata, annual CSV accounting, and sanitized operations history.

## Explicitly not claimed
- The 432 cases are automated data-quality test scenarios, not 432 completed product features.
- No live GBD download or provider license verification was performed in this batch.
- No production ETL, production migration, restore, secret update, paid service activation, merge or deployment was performed.
- Forecast validity, calibration and epidemiological usefulness still require source-backed historical backtesting and human domain review.
