# Publication corrections, notifications and export integrity

This change adds framework-independent contracts only. It does not add database
persistence, API routes, authentication, background workers, email delivery, or
file rendering.

## Corrections and retractions

Publication changes are append-only, content-addressed events bound to one
organization, artifact and publication. Each event carries a controlled reason
code, a documented explanation, actor, timestamp and previous-event hash.
Correction events may be followed by further corrections. Superseding and
retraction are terminal for that publication history. Superseding requires a
distinct replacement publication identifier. The caller must verify that the
replacement exists, is approved, and is correctly linked before committing.

The hash chain detects accidental or unsophisticated alteration but is not
tamper-proof by itself. Production use requires append-only persistence,
transactional compare-and-append, authorization, independent chain-head
anchoring, retention policy and operational review. A correction must never
silently overwrite a published artifact.

## Notification outbox contract

Notification intents contain no recipient addresses or message bodies. They
identify a bounded audience, locale, change-event hash and idempotency key.
A future transactional outbox must persist the publication event and intents
in one transaction, enforce a unique key per organization, retry delivery
safely, and record delivery outcomes without exposing personal data. This
module does not send notifications.

## Reproducible exports

An export manifest binds the artifact version and publication manifest to
dataset snapshot, analysis provenance and exact rendered-content digest. It
bounds formats and output size and supports optional expiry. Public exports
fail closed unless every source license is verified; internal exports may
retain restricted or unknown license states and must remain access-controlled.

The renderer must hash the exact bytes it emits and store or stream those same
bytes. It must not reconstruct an export later from mutable source data.
Production delivery additionally requires authorization, safe content
disposition, private object storage, expiry enforcement, download audit events,
and deletion/retention controls. No raw records or rendered files are stored
by these domain contracts.

## Scientific and product boundaries

These contracts do not establish epidemiological validity, clinical accuracy,
or source redistribution rights. A public URL or accessible dataset is not
automatically licensed for commercial redistribution. Licensing remains
human-reviewed source by source. No Neon, production database, paid service,
billing, deployment or production publication is involved.
