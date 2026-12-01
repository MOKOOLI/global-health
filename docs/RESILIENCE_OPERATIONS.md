# Global Health Atlas — Resilience Operations

## Scope and evidence levels

The Resilience Center separates:
- **Live probe:** timestamped HTTP checks of the public website and API health endpoint, plus a SQL `SELECT 1` from the API runtime.
- **Recorded transition:** a change between consecutive probe states, persisted in `resilience_event` when the database is writable.
- **Tabletop simulation:** a documented scenario and response plan; it never disables services, mutates production data, or performs failover.
- **Unverified control:** a control for which the application has no technical evidence yet.

A live probe is not a provider SLA or a global synthetic-monitoring guarantee. Probe failures may reflect DNS, TLS, routing, or transient network conditions. The API checks its own database path; this is not a Neon control-plane status check.

## Environment configuration

Set the following on the **API service** in Render:
- `RESILIENCE_ADMIN_TOKEN`: a long, unique random secret (at least 32 random bytes). Store it only in the service's secret environment configuration. Never commit it, put it in a URL, or share it in screenshots.
- `RESILIENCE_WEB_URL` (optional): public website URL. Defaults to `https://global-health-nu.vercel.app`.
- `RESILIENCE_API_HEALTH_URL` (optional): API health endpoint. Defaults to `https://global-health-api.onrender.com/api/health`.

The token protects `POST /api/resilience/simulate` and `GET /api/resilience/events`. If it is not configured, those endpoints deliberately return 503. The public live endpoint returns aggregate component state only and does not reveal secrets or connection strings.

## Endpoints

- `GET /api/resilience/live` — live web/API/database probes. Stores only state transitions when the database is available.
- `POST /api/resilience/simulate` — protected tabletop exercise. Supported scenarios: `database_outage`, `api_outage`, `feed_outage`, `backup_restore`, `cloud_region`.
- `GET /api/resilience/events?limit=50` — protected audit history; maximum 200 events.

## Scheduled monitoring

`.github/workflows/resilience-monitor.yml` runs every 15 minutes after it is merged into the repository's default branch, and can also be started manually. It probes the public website and calls the API live-assessment endpoint. The workflow run history is an independent monitoring record; state transitions are persisted by the API when its database is writable. If the API itself is unavailable, the GitHub Actions run records the failed check externally.

## Backup verification and disaster recovery

A checksum validates that an artifact matches its manifest; it does **not** prove that the database can be restored. Do not label backup recovery as passed until all of the following are completed in an isolated Neon branch or disposable database:
1. Identify a dated backup/snapshot and verify its manifest and checksum.
2. Restore into an isolated target; never overwrite Production for a routine exercise.
3. Verify schema/table presence and row counts for critical tables.
4. Run representative read-only queries and application smoke tests.
5. Record backup timestamp, restore completion timestamp, measured RPO, measured RTO, operator, and evidence link.
6. Delete the isolated test branch only after evidence is captured and retention requirements are met.

The tabletop `backup_restore` exercise only records the plan. It does not claim that a restore was executed. Automated restore verification requires a separately authorized disposable database/branch and credentials with narrowly scoped permissions.

## Operational security

- Keep administrator history and simulation endpoints protected by the server-side token.
- Do not expose provider secrets, database URLs, private origin details, or raw exception messages in public UI.
- Do not run destructive fault injection against Production. Use tabletop exercises first, then isolated staging experiments.
- Review API origin exposure and trusted-proxy configuration separately; never trust forwarded client IP headers from a directly reachable origin. The repository Blueprint now defaults `TRUST_PROXY=false`; this does not retroactively change an existing Render service environment.
- The current Render API service is publicly reachable. Verify its actual `TRUST_PROXY` runtime value in the Render dashboard and keep it false unless direct-origin access is restricted to a verified trusted proxy. Do not treat the Blueprint default as proof of the live setting.
- Confirm the actual Render environment variables and service access settings before treating proxy or rate-limit controls as verified.
- The frontend and API now apply baseline browser security headers (MIME sniffing, framing, referrer and permissions policy; HSTS on HTTPS responses). A restrictive Content-Security-Policy is intentionally deferred until inline and third-party asset requirements are inventoried and tested.
- Establish measured RTO/RPO with service owners; illustrative targets in the UI are not approved SLAs.
