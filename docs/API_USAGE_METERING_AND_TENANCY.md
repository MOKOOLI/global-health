# API usage metering and organization tenancy

**Status:** implementation foundation; not production billing or a tenant-isolation feature.

## What is implemented

The API middleware records bounded, process-local request counters for /api/* requests. The meter aggregates by API tier, HTTP method, route template and response status. It retains a rolling window (default: 60 minutes) and bounds route cardinality.

The meter intentionally does not collect:
- client IP addresses or forwarded-IP headers;
- API key values, key hashes, key prefixes or owner identifiers;
- query strings, request bodies, response bodies or raw request URLs;
- patient-level or epidemiological payload data.

The meter is not exposed through a public endpoint. It is not a source of billing evidence, customer invoices, contractual SLA reports or durable analytics. Counters are local to one process, reset on restart and are not shared across workers or replicas.

## Current API access controls

- API keys are stored as SHA-256 hashes and the plaintext key is shown only at creation.
- Keys are operator-issued; public self-service issuance is disabled.
- Revocation invalidates the local key cache immediately.
- Tier request limits are currently enforced by an in-process sliding window unless a shared Redis limiter is configured.
- The in-process limiter is not globally accurate across multiple workers or replicas.
- Redis limiter currently uses fixed windows and fails open during Redis outages. This trade-off must be revisited before offering contractual quotas.

## Required design before commercial metering

### 1. Organization identity and isolation

Introduce explicit organization and membership records only after a reviewed migration plan. An API key must belong to exactly one organization and carry a stable, non-secret key identifier. Every organization-owned resource must be scoped through a server-derived organization identity, never a client-supplied organization ID.

Required controls:
- deny-by-default authorization;
- organization membership roles (owner, admin, analyst, viewer);
- key-level scopes and revocation;
- cross-tenant access tests for every organization-owned route;
- audit events for membership and key lifecycle changes;
- no patient-level data in tenant metadata or audit payloads.

### 2. Durable usage ledger

A production ledger needs an idempotent event identity, UTC event time, organization ID, key ID, route template, method, status class, counted unit and policy version. Do not store raw IP addresses, key secrets, query strings or request bodies.

The durable event pipeline must define:
- duplicate-event handling and retry semantics;
- retention and deletion policy;
- aggregation windows and late-arriving events;
- reconciliation against gateway/request totals;
- tamper resistance and auditability;
- data residency and privacy review.

### 3. Quota enforcement

Before publishing quotas, define whether each limit is per key, organization, endpoint, or a combination. Define calendar-month boundaries in UTC, burst policy, concurrency limits, grace behavior, 429 response contract, and what happens when the quota store is unavailable.

A distributed limiter and durable usage ledger are separate responsibilities. A rate limiter is not a billing ledger.

### 4. Institutional reporting

Only expose usage reports behind verified organization membership and explicit authorization. Reports must state their window, timezone, aggregation delay, exclusions, and whether they are estimates or contractually reconciled totals.

### 5. Commercial and legal gates

No paid plan should be activated until source-by-source commercial reuse and redistribution rights are reviewed. Public access to a source does not imply permission to resell it or expose it through a paid API.

No payment provider, checkout, subscription, billing secret, or production database migration is part of the current implementation.

## Rollout gates

1. Keep the current in-memory meter private and explicitly non-billable.
2. Add a reviewed organization/key data model and migration plan.
3. Test isolation and authorization with disposable SQLite/PostgreSQL CI databases.
4. Add a durable usage ledger and reconcile it under retries and worker restarts.
5. Validate distributed quotas under multiple workers and store outages.
6. Conduct privacy, security, source-license and operational-cost reviews.
7. Only then propose paid pilot terms and pricing for explicit approval.

## Cost and environment policy

Development and CI must use local SQLite or disposable CI PostgreSQL. Do not use the production Neon database for tests, load tests, migrations or experiments. Do not introduce a paid Redis or other hosted dependency without explicit approval.
