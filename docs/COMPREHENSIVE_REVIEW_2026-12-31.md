# Global Health Atlas — Comprehensive engineering review
Date: 2026-12-31
Scope: repository main branch, open pull requests, GitHub Actions definitions, backend persistence/rate limiting, ETL feed configuration, frontend build configuration, and recent operational evidence.

## Executive status

This review is based on the repository state at main commit `d0c759781a7fa336f1ac493a11e69ceb1b4ef516`. Production was not modified. A dedicated branch, `audit/global-health-comprehensive-hardening`, contains the first safe hardening changes.

The site and API readiness were previously observed passing through the scheduled uptime workflow. That proves endpoint availability at probe time only; it does not prove current upstream data freshness, scientific validity, backup recoverability, or global availability.

## Changes applied in this branch

- Added least-privilege `permissions: contents: read` to all six existing GitHub Actions workflows.
- Added CI concurrency grouping with queued serialization (rather than cancelling active validation) to avoid interrupting required checks during rapid commits.
- No production deployment, database mutation, PR merge, secret change, paid service, or external transaction was performed.

## Additional implementation delivered after the initial review

- Fixed an API-key revocation cache gap: revoking a key now invalidates its cached tier immediately on the current worker; a regression test first warms the cache, revokes the key, then asserts the next request is rejected without a manual cache flush.

- Added strict live-feed manifest validation before any feed dispatch: required fields by feed kind, unique names, supported feed types, boolean enabled flags, NNDSS placeholder rejection when enabled, CSV country-key validation, bounded retry configuration, and validation of requested feed names.
- Added `python -m etl.run validate-feeds`, which checks the manifest without opening a database connection.
- Added this preflight to Backend CI and documented it in the README.
- Added regression tests for duplicate names, enabled NNDSS placeholders, disabled NNDSS templates, unsupported feed kinds, invalid country-key types, and non-boolean enabled flags.

## Expanded implementation batch

- Added a separate liveness endpoint (`/api/health/live`) that remains independent from database readiness (`/api/health/ready`), making container/process health distinct from dependency readiness.
- Expanded the read-only operations summary with aggregate counts for fresh, stale, failed, never-succeeded and unclassified feeds, a synthetic-source count, and a sanitized latest-failure summary.
- Hardened Atom XML link serialization by quoting URL attributes with XML-aware attribute escaping; untrusted quote and markup characters cannot break out of the `href` attribute.
- Made feed-manifest validation non-mutating, retained normalized feed names in returned validated copies, rejected boolean retry counts, normalized selected feed names, and rejected blank or unknown feed filters.
- Added a broad parameterized backend hardening matrix with more than 100 validation scenarios across manifest shape, field types, enabled flags, retry bounds, selected feed names, NNDSS placeholders/geographies, CSV mapping fields, and safe operational endpoints.
- Added regression coverage for Atom XML escaping, liveness/readiness separation, security headers, operations-summary privacy and feed freshness aggregates.
- CI now runs Python bytecode compilation before pytest.
- Annual CSV ingestion now rejects unsupported country-key/data-quality modes, ignores non-finite or out-of-range years and negative values, checks confidence-interval ordering and containment, and fails on duplicate country/year/sex/age strata before database upsert.
- Annual CSV loading now cross-checks ISO3 codes against the seeded country reference table, reports unknown codes as unmatched, and prevents foreign-key failures from syntactically valid but unsupported codes.
- Weekly surveillance writes now validate ISO3 shape, Monday (ISO) or Sunday (CDC MMWR) week starts, metric/unit compatibility, finite non-negative values, and 0–100 bounds for ILI percentages before any persistence.
- Added regression cases for invalid annual values and intervals, duplicate annual strata, weekly-series type/range errors, and a valid zero-inclusive weekly series.

## Database migration and recovery foundation added in the next batch

- Added Alembic configuration, online/offline migration environment, revision template and a non-destructive baseline revision.
- The baseline creates missing tables for new databases but does not alter existing table definitions. Its downgrade intentionally does not drop tables; existing databases require schema-drift review before baseline adoption.
- Added explicit CLI commands: `db-upgrade`, `db-current`, `db-history` and `db-check`. These run before the legacy `init_db()` path and are not automatically invoked by API startup.
- Backend container now includes migration files and Alembic configuration.
- PostgreSQL backup creation now uses a private temporary file, gzip verification, atomic rename, SHA-256 sidecar and bounded retention.
- Added offline backup verifier and a guarded restore script. Restore requires explicit opt-in, exact target database-name confirmation, checksum verification, an empty-database preflight and `psql ON_ERROR_STOP`; it does not drop the target database.
- Added a database operations runbook describing backup, schema-drift review, disposable restore drills, and evidence required before declaring RPO/RTO.
- Added migration integration tests, schema/table/column/unique-key/foreign-key contracts, CLI integration checks, backup/restore script syntax and safety tests.
- CI now checks migration discovery and shell syntax.

These are implementation and automated-test foundations only. No migration has been run against Production, no backup has been taken from Production, and no restore drill has been performed.

## ETL observability and ingestion-integrity batch

- Extended existing ETL run records with versioned JSON metrics in the existing message field; no production schema migration is required for this layer.
- Recorded duration, run start/finish timestamps, attempts, fetched/parsed/rejected/inserted/updated/skipped/duplicate counts, source observation date, and classified failure type/category where measurable.
- Unknown fetched-row counts remain null rather than being fabricated.
- Weekly surveillance writes distinguish inserts from updates, report unknown-country rows as rejected, and record the latest observed week.
- WHO GHO ingestion records raw rows fetched, rows accepted after parsing/country validation, rejected rows, inserted/updated counts and latest observation year.
- Fixed a latent duplicate-key failure in WHO observation upserts: duplicate provider rows now collapse deterministically with last-row-wins semantics, and are counted explicitly.
- Live feed reports include attempts and duration. A zero-write success is explicitly described as "no new rows written", not as proof the source had no observations.
- Surveillance upserts distinguish genuinely changed rows from unchanged rows; live outcomes are now separated into new inserts, existing-row updates, unchanged source observations, no new writes, and unreported counts.
- Source-health output now separates ETL execution freshness from observation freshness, including observation age and future-dated data. Custom weekly CSV feeds are included in the source-code mapping.
- Added a read-only /api/ops/etl-runs endpoint with bounded pagination/filtering and safe structured metrics. Raw exception strings and secrets are not returned. Operations summary now includes the latest run metrics and safe failure category.
- Added regression tests for retry counts, zero-write semantics, failure classification, insert/update/reject counts, duplicate upsert behavior, WHO telemetry and endpoint validation.

This telemetry is intentionally connector-aware: unmeasured provider response counts remain null. It does not claim that all feed adapters yet report raw bytes, source row counts or publication timestamps. CDC NNDSS remains disabled pending label/geography verification.

## Findings and required work
### 1. Data infrastructure and schema evolution
- `backend/app/db.py:init_db()` calls SQLAlchemy `Base.metadata.create_all(engine)` at application startup.
- There is no migration framework or versioned migration history in the reviewed main tree.
- This is acceptable for creating missing tables in a new database, but it is not a safe schema-upgrade strategy for an existing production database.
- Required: introduce Alembic with a reviewed baseline migration; test upgrade from a production-like schema and rollback/forward-recovery strategy before changing startup behavior.
- Required: document backup retention, restore drills, RPO/RTO, and prove restore into an isolated database before claiming disaster recovery.

### 2. Global disease and indicator coverage
- The catalogue is anchored on 63 ICD-10 disease entries; catalogue breadth must not be represented as observed data coverage.
- README documents that broad GBD coverage requires a user-exported IHME CSV; there is no confirmed public bulk API integration.
- Required: publish a per-disease × measure × country × year coverage matrix, distinguish zero from missing, and show source/denominator/age/sex metadata.
- Required: keep IHME licensing and any commercial restrictions attached to each imported dataset; do not infer permission from public accessibility.

### 3. Live surveillance and feed health
- `backend/etl/live_feeds.json` contains WHO GHO, WHO DON, CDC HAN, OWID mpox, WHO COVID and CDC FluView enabled.
- CDC NNDSS measles remains disabled with `FILL_ME` label/geography placeholders. It must remain disabled until exact provider labels and geography codes are validated.
- Zero newly ingested rows must be classified as: no new upstream records, source returned no records, parser/schema drift, or ingestion failure. A bare zero is not sufficient operational status.
- Required: persist per-feed HTTP status, fetched/parsed/rejected/inserted/updated counts, source observation dates, retrieval timestamp, and a structured failure reason.
- Required: alert on repeated failures and unexpected zero-yield only after source-specific cadence/grace periods have been curator-verified.

### 4. Early warning and forecasting
- Weekly surveillance series and annual burden observations are separate data models; preserve this distinction in all public charts and exports.
- Forecasts and statistical flags must remain explicitly indicative, back-tested, uncertainty-aware, and never described as official outbreak declarations.
- Required: evaluate calibration and false-alert rates by disease/source/region, include reporting-completeness context, and prevent annual modelled estimates from entering weekly outbreak detection.

### 5. Country intelligence
- Required: expose latest observation date, source retrieval time, reporting completeness, population denominator year, source coverage, and missingness in country profiles.
- Do not interpret missing reports as zero cases or absence of disease.
- Required: ensure all country comparisons align measure, unit, age, sex, period, case definition and estimation status.

### 6. Disease intelligence
- Required: establish curator-reviewed crosswalks between ICD-10/ICD-11, WHO indicators, GBD causes and national case definitions.
- Similar names alone do not establish equivalence.
- Required: retain provenance, uncertainty intervals, licence and source citations in every downloadable dataset.

### 7. Data quality
- Required: non-destructive validation for impossible values, percentage bounds, invalid confidence intervals, duplicate strata, unit mismatch, implausible jumps and population-denominator mismatch.
- Statistical outliers must be review signals, not automatic deletions.
- Required: provide tests for synthetic-source exclusion and missing-vs-zero semantics.

### 8. Research intelligence and reproducibility
- Required: every analysis export should include query parameters, data snapshot/version, retrieval date, source citations, transformation version, inclusion/exclusion rules and software version.
- Required: reproducible CSV/JSON exports and a manifest with checksums.
- Do not imply that generated narrative or AI summaries are peer-reviewed evidence.

### 9. Developer ecosystem
- Required: document API authentication, quotas, error semantics, versioning and deprecation policy.
- The current in-process limiter is not shared across workers. Redis support exists but is optional; Redis outage intentionally fails open.
- Before horizontal scaling, either require a shared limiter or explicitly accept and document per-replica limits. If Redis is used, define outage policy and monitoring.
- API-key daily usage counters and developer self-service must be reviewed for privacy, retention and abuse prevention before exposure.

### 10. Frontend and UX
- Required: run route regression, typecheck, production build, accessibility checks, RTL/LTR visual review and mobile checks on every UI batch.
- The current Next.js config disables linting during build; restore lint/type quality gates separately rather than relying on build alone.
- Required: show retrieval time and observation period separately and make data-quality disclaimers visible in maps, tables, charts and exports.

### 11. Security and resilience
- Baseline security headers and API-key hashing are present.
- `trust_proxy` defaults to false; enable only behind a trusted proxy that overwrites forwarding headers.
- Redis rate limiting fails open on Redis errors; document this as a deliberate availability/security trade-off.
- Required: audit CORS, admin endpoints, secret handling, log redaction, dependency advisories, SSRF boundaries and authorization tests.
- Required: run a real restore drill and verify monitoring from an external runner. A green uptime check is not a backup test or an SLA.

### 12. Production and release
- No GitHub Release was observed in the reviewed repository state.
- Required: define release tags, changelog, migration gate, CI green gate, deployment rollback, data snapshot retention, privacy notice and incident response.
- Current scheduled workflows should be monitored for overlap and Actions-minute consumption; the new CI concurrency rule reduces duplicate CI runs but does not alter ETL schedules.

## Open pull requests

- PR #39 contains a broad 200-commit, 42-file intelligence/developer-platform change set and is reported as non-mergeable/diverged from main. It must not be merged wholesale. Rebase or reconstruct it in smaller logical slices, inspect each diff, and run the full test/build matrix.
- PR #38 is documentation-oriented and should still be checked against current commands and paths.
- PR #30 narrows CDC HAN ingestion; validate its URL filter against current provider responses and regression fixtures.
- PR #25 adds preparedness guidance; verify all linked WHO references and ensure user-entered assessments remain local and clearly non-certifying.

## Validation still required

GitHub Actions run [53007556023](https://github.com/MOKOOLI/global-health/actions/runs/53007556023) completed successfully on code commit `a4d18cd45ebf1ad46e0fa698fac6d3e3024c28dd`: Backend dependency installation, `python -m etl.run validate-feeds`, full `pytest` suite, frontend `npm ci`, TypeScript check, and production build all passed. The later branch-head commit only updated this review document and PR metadata; its own CI run is queued. No deployment, migration, live ETL, or restore drill was executed.

## Acceptance gates

1. Backend tests and new migration upgrade tests pass against SQLite and PostgreSQL.
2. Frontend route tests, typecheck and production build pass.
3. Feed tests cover empty responses, schema drift, duplicate ingestion and source outages.
4. A sample export is independently reproducible from its manifest.
5. Security tests cover API keys, proxy trust, admin routes, rate-limit fallback and secret leakage.
6. A backup is restored to an isolated database and validated.
7. Production readiness, data freshness and source quality are reported as separate states.
8. All source licences and citations are reviewed before any paid/commercial feature is enabled.

## Change control

This branch is intentionally non-production. Merge only after CI and review. No PR was merged and no production data was altered.
