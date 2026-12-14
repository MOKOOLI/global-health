# Developer API

Global Health Atlas exposes a JSON API for research, education and software integration.

- Interactive OpenAPI reference: `/docs`
- OpenAPI schema: `/openapi.json`
- Data-source and licence register: `/api/licenses`
- API keys are created by an operator; there is no public self-service key signup.

## Authentication

Send a key in the `X-API-Key` header:

```http
GET /api/surveillance/mpox/sources/observatory
X-API-Key: gha_your_key
```

Keys are shown once at creation and only their SHA-256 hashes are stored. Do not commit keys to source control, place them in browser JavaScript, or share them in public issue reports. Revoke a compromised key using its displayed prefix.

An operator creates a key from the backend environment:

```bash
cd backend
python -m etl.run apikey create --owner researcher@example.org --tier free
python -m etl.run apikey create --owner lab@example.org --tier academic
python -m etl.run apikey revoke --prefix gha_xxxx
```

The create command prints the secret once. Store it in a password manager or secret manager.

## Current request limits

| Tier | Requests per minute |
|---|---:|
| Anonymous | 120 |
| Free | 240 |
| Academic | 600 |
| Pro | 2,400 |

Successful responses include `X-RateLimit-Limit` and `X-RateLimit-Remaining`. A throttled request returns HTTP `429` and `Retry-After`. An invalid or revoked key returns HTTP `401`.

The default limiter is in-process and intended for a single API worker. Configure `REDIS_URL` for shared limiting across workers. The Redis limiter currently fails open during a Redis outage; operators should monitor that dependency.

## Private usage dashboard

An authenticated key can inspect its own rolling 30-day usage:

```bash
curl -sS 'https://YOUR_HOST/api/developer/usage' \
  -H 'X-API-Key: YOUR_KEY'
```

The response includes the key prefix and tier, daily request/success/error counts, and the tier's per-minute ceiling. It never returns the secret or another key's activity. The Developer Portal also provides a password-style key entry field; the key is held only in page memory for that session and is not written to local storage. Use it only on a trusted device over HTTPS, and clear the field when finished.

Daily counters are persisted by key hash and UTC date. They include authenticated requests admitted by the rate limiter; rejected 429 attempts and invalid-key requests are not included. The dashboard request itself is recorded immediately after its response, so it appears on the next refresh. The latest response's `X-RateLimit-Remaining` header is the authoritative remaining count for that request's rate-limit window; the dashboard does not estimate it from daily totals.

## Research API access applications

Researchers can submit an academic-access application from the Developer Portal. The public endpoint is:

```http
POST /api/developer/access-requests
Content-Type: application/json
```

Required fields: `name`, `email`, `institution`, `research_area`, and a `purpose` statement of at least 30 characters. Optional `expected_volume` accepts `low`, `moderate`, `high`, or `unknown`. A hidden `website` honeypot is used for basic bot filtering. Duplicate active applications for the same normalized email are rejected.

Applications are private operational records with `pending`, `approved`, or `rejected` status. They are **not** API credentials. Approval does not automatically create a key, change a tier, or grant rights beyond the applicable source licences.

### Operator review

Set a long, unique `API_ACCESS_ADMIN_KEY` secret in the backend environment. Without it, review endpoints remain disabled. Never put this value in frontend configuration or expose it in browser code.

List pending applications:

```bash
curl -sS 'https://YOUR_HOST/api/developer/access-requests' \
  -H 'X-API-Access-Admin-Key: YOUR_ADMIN_SECRET'
```

Filter by status with `?status=approved`, `?status=rejected`, or `?status=all`. Review a request:

```bash
curl -sS -X PATCH 'https://YOUR_HOST/api/developer/access-requests/REQUEST_ID' \
  -H 'Content-Type: application/json' \
  -H 'X-API-Access-Admin-Key: YOUR_ADMIN_SECRET' \
  -d '{"status":"approved","admin_note":"Academic use reviewed; issue an academic key manually."}'
```

After approval, an operator may create a separate API key using the CLI instructions above and communicate it through an approved secure channel. Do not send keys in public comments or include them in application notes. The review endpoints expose applicant contact and research details, so restrict the admin secret to authorized operators and rotate it if exposed.


## API performance telemetry

- `GET /api/metrics/performance?days=7` returns privacy-preserving aggregate request counts, 5xx error rates, average latency, maximum latency, and a coarse p95 latency bucket by HTTP method and route template.
- Supported windows are 1, 7, and 30 days. The endpoint is public and contains aggregate operational metadata only.
- Middleware records API response latency and daily aggregates in the application database. It excludes the metrics endpoint itself to avoid self-measurement feedback.
- The system stores no IP addresses, query strings, request bodies, API keys, or per-user request histories. Route templates are used instead of concrete URLs.
- The p95 field is an approximate bucket (`100`, `300`, `1000`, or `>1000` ms), not an exact percentile. It should not be used as a contractual SLA.
- Metrics are written after each response; database write failures are logged and do not fail the user's API request. This adds a small database write per API request, so operators should review overhead under sustained high traffic.
- Daily rows use UTC dates and are retained until an operator configures a cleanup policy. No automated retention purge is currently enabled.

## Data freshness intelligence

- `GET /api/data-freshness` summarizes the latest ingestion timestamp and latest observation year for each source-backed indicator.
- Retrieval age is classified as `fresh` (0–30 days), `aging` (31–90 days), or `stale` (>90 days). Missing retrieval timestamps are classified as `unknown`.
- Synthetic sources are excluded. Results are grouped by source and indicator and include observation counts.
- The latest observation year is deliberately separate from retrieval age: an older reference year can be a valid periodic estimate, while a recently retrieved record can still describe an older year.
- Publication cadence is **never guessed** from sparse observations. A curator can configure a source interval and grace period; only then does the API report `on_schedule`, `overdue`, or `late`. Sources without a schedule remain `unconfigured`.
- Cadence rules: `on_schedule` when retrieval age is at most interval + grace; `overdue` when it is at most 2 × interval + grace; otherwise `late`. These are operational flags, not proof that a provider missed a formal release.
- The bilingual service dashboard displays cadence counts and each indicator's configured interval.

Configure schedules from the backend environment:

```bash
cd backend
python -m etl.run source-cadence list
python -m etl.run source-cadence set --source-code who-gho --interval-days 90 --grace-days 21 --label quarterly --reference-url https://www.who.int/data/gho
```

Replace the example source code and cadence with the provider's documented release schedule. Use `--interval-days 365 --label annual` for annual sources, for example. The reference URL should point to the source's release methodology or schedule when available.

Example API request:

```bash
curl -fsS https://YOUR_API_HOST/api/data-freshness
```


## Service status and operational checks

- `GET /api/status` returns a public operational snapshot: API process status, database connectivity, whether the core country/disease catalogue is populated, process uptime, and basic loaded-row counts.
- The bilingual dashboard is available at `/{locale}/status` and refreshes automatically every 60 seconds; manual refresh is also available.
- The GitHub Actions workflow `.github/workflows/external-status-probe.yml` independently probes the public web app and API status endpoint from a GitHub-hosted runner every 15 minutes. It can also be started manually from the repository's Actions tab.
- Each probe run uploads a JSON report artifact retained for 14 days. Failed checks fail the workflow and remain visible in the run logs. This gives a low-cost external signal and short-term evidence history without a paid monitoring provider.
- Scheduled GitHub Actions runs can be delayed, and an outage can prevent the workflow from uploading a report for that interval. GitHub run history/logs are therefore evidence, not a contractual uptime record or a complete multi-region monitor.
- These checks do not probe WHO/GBD upstream services, guarantee data freshness, certify scientific quality, or promise uptime.

Example:

```bash
curl -fsS https://YOUR_API_HOST/api/status
```

## Official lightweight clients

### Python

The dependency-light client is in `clients/python/ghatlas.py`:

```python
from ghatlas import Atlas

atlas = Atlas("https://YOUR_API_HOST", api_key="YOUR_KEY")
catalogue = atlas.json("/api/diseases", only_with_data=True)
usage = atlas.developer_usage()
print(len(catalogue), usage["totals"]["requests"])
```

The client also provides `surveillance_status`, `source_profiles`, `source_observatory`, `source_alerts`, `data_freshness`, `age_standardise`, and `apply_for_research_access`.

### JavaScript

A dependency-free Fetch client is available at `clients/javascript/ghatlas.mjs`:

```javascript
import { GlobalHealthAtlas, AtlasApiError } from "./ghatlas.mjs";

const atlas = new GlobalHealthAtlas({
  baseUrl: "https://YOUR_API_HOST",
  apiKey: process.env.GHA_API_KEY, // server-side only
});
const countries = await atlas.countries({ q: "Germany" });
const status = await atlas.surveillanceStatus("mpox", { lang: "en" });
console.log(countries.length, status.as_of);
```

The JavaScript client exposes `meta`, `countries`, `diseases`, `ask`, `surveillanceStatus`, `dataFreshness`, `ageStandardise`, `developerUsage`, and `applyForResearchAccess`. It surfaces HTTP status and `Retry-After` on errors; callers should back off after HTTP 429. Do not embed API keys in browser bundles or public repositories.

## Examples

```bash
curl -sS 'https://YOUR_HOST/api/surveillance/mpox/sources/observatory' \
  -H 'X-API-Key: YOUR_KEY'
```

```python
from ghatlas import Atlas

atlas = Atlas("https://YOUR_HOST", api_key="YOUR_KEY")
status = atlas.json("/api/surveillance/mpox/status", lang="en")
observatory = atlas.source_observatory("mpox")
print(status["as_of"], observatory["snapshots"])
```

## Useful endpoints

| Endpoint | Purpose |
|---|---|
| `GET /api/surveillance/diseases` | Available disease datasets |
| `GET /api/surveillance/board` | Multi-disease overview |
| `GET /api/surveillance/{slug}/status` | Country-level status and data timestamp |
| `GET /api/surveillance/{slug}/sources` | Source metadata and provenance |
| `GET /api/surveillance/{slug}/sources/history` | Persisted source snapshots |
| `GET /api/surveillance/{slug}/sources/monitoring` | Current operational checks |
| `GET /api/surveillance/{slug}/sources/readiness` | Explainable operational readiness |
| `GET /api/surveillance/{slug}/sources/alerts` | Derived operational alerts |
| `GET /api/surveillance/{slug}/sources/observatory` | Historical source operations timeline |

## Data use and scientific interpretation

- Review `/api/licenses` and the provider's current terms before redistributing or using data commercially. The source register is a working register; entries marked unverified are not legal clearance.
- Preserve source attribution and data-quality labels when redistributing results.
- Operational source readiness and alerts describe freshness, completeness and provenance metadata. They are not scientific validity scores, diagnoses, or outbreak declarations.
- Synthetic test data must never be treated as real-world observations.
- API keys provide rate-limit tiers, not permission to bypass source licences or redistribute restricted data.

## Operational notes

- Public key self-registration and online billing are not implemented.
- Rate-limit counters are shared only when Redis is configured.
- The API is not a clinical decision-support device.

## Data quality intelligence

- `GET /api/data-quality?limit=50000` performs a read-only screening pass over non-synthetic observations.
- Checks include negative values for non-negative measure units, percentages outside 0–100, invalid lower/upper intervals, point estimates outside supplied intervals, and statistical outliers within a country-indicator-sex-age series.
- Statistical screening requires at least five observations and uses a conventional 1.5×IQR fence. This is a review signal, not an automatic rejection rule.
- The response includes counts by issue type, up to 100 example flags, scan coverage and a truncation indicator. The default scan limit is 50,000; allowed values are 1,000–100,000.
- The endpoint never modifies or deletes observations. Synthetic sources are excluded.
- Duplicate natural keys are guarded by the database uniqueness constraint. The endpoint does not claim to detect upstream duplicates that were rejected before ingestion.
- Cross-source disagreement and source-specific plausibility ranges are not inferred. Human review and provider documentation remain necessary before correcting or excluding data.

Example:

```bash
curl -fsS 'https://YOUR_API_HOST/api/data-quality?limit=50000'
```

Python SDK:

```python
report = atlas.data_quality(limit=50000)
print(report["summary"]["issues_by_type"])
```

JavaScript SDK:

```js
const report = await atlas.dataQuality({ limit: 50000 });
console.log(report.summary.issues_by_type);
```



## Cross-source alignment candidates

`GET /api/concordance/candidates` returns candidate records that share a disease identifier, measure, exact unit, age-standardization flag, country, year, sex and age group across at least two non-synthetic sources. Optional filters: `country=DEU`; scan limit: `limit=10000` (100–20,000).

This is a discovery aid, **not a validated concordance score**. Matching metadata does not establish identical case definitions, denominators, population coverage, estimation methods or uncertainty methods. The endpoint therefore labels every group `requires_curator_confirmation=true`, does not calculate percentage differences or rank source quality, and excludes synthetic sources. Review each source's official definition and methodology before creating an approved crosswalk or comparing values. Results are capped at 200 candidate groups and report scan truncation.
