# Controlled report corrections, withdrawals and reproducible exports

## Scope
Framework-independent contracts only. No persistence, API routes, authentication, email delivery, object storage, rendering, billing, Neon use or deployment.

## Corrections and withdrawals
A correction binds the previous publication manifest to a different replacement manifest, uses controlled reason codes and records severity. The old version is never overwritten. Create and review a new immutable artifact version through the existing research lifecycle before publishing it. A withdrawal preserves the manifest and a public notice; it is a tombstone, not deletion.

## Publication event integrity
Events form a SHA-256 linked sequence with constrained state transitions. This detects accidental or unsophisticated modification, but is not tamper-proof without append-only storage, strict write permissions, atomic persistence and periodic external anchoring of chain heads.

## Notification outbox
Notification intents contain identifiers, a template code and recipient group only. They exclude email addresses, phone numbers, message bodies and arbitrary user content. Production delivery needs idempotency, retry/backoff, dead-letter handling, delivery receipts, consent/preferences and tenant-scoped recipient resolution.

## Reproducible exports
Export manifests bind organization, publication manifest, format, timestamp, byte length, content SHA-256 and source-license states. Public exports fail closed unless every source is verified. Internal exports preserve unverified/restricted status and do not grant redistribution rights. The caller must hash the exact immutable bytes stored and serve those same bytes.

## Production gates
- Atomic version/review/publication/event/outbox transactions.
- Server-side authorization and tenant isolation on every read/write/export.
- Durable append-only event storage and external chain-head anchoring.
- Reviewer/publisher separation enforced server-side.
- License re-check at export time and human review of commercial rights.
- Immutable object storage, checksum verification and expiring download URLs.
- Correction banners, withdrawal tombstones, cache invalidation and subscriber notices.
- Privacy, retention, audit access controls and export abuse limits.

Operational reproducibility does not establish epidemiological validity, clinical validity, causality or calibrated error rates.
