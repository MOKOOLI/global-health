# Audit, invitations and reproducible research domain

**Status: pure domain foundations with automated tests. No persistent tenant workflow or production integration is enabled.**

## 1. Audit events

The audit event builder accepts only bounded identifiers and a small set of event fields. It deliberately has no arbitrary metadata or payload field, so callers cannot accidentally serialize API keys, invitation tokens, email bodies, IP addresses, patient-level data, query strings or report contents into the event.

Events are canonicalized and SHA-256 hash-chained. The verifier detects mutation, reordering and broken links. A hash chain stored in a database that an attacker can rewrite is not independently tamper-proof: production use requires append-only write controls, restricted administration, periodic external anchoring of chain heads, retention policy and restore/replay tests.

## 2. Organization invitations

Invitation tokens are generated with a cryptographically secure random generator; only a SHA-256 digest is placed in the returned invitation record. The pure accept transition checks:
- pending status and expiry;
- constant-time token digest comparison;
- normalized email match;
- one-time transition to accepted.

Only admin, analyst and viewer roles can be invited. Owner transfer is deliberately excluded from invitations. Lifetime is capped at 14 days. The caller must persist acceptance atomically and enforce uniqueness for active organization membership; this module does not provide persistence, mail delivery, throttling or HTTP endpoints.

## 3. Research workspace artifacts

The research artifact contract requires bilingual locale selection (Persian or English), explicit methodology, source version, retrieval timestamp, HTTPS source URL, license status, coverage note and limitations for every evidence item. Evidence types distinguish reported, estimated, modelled and synthetic inputs.

A deterministic reproducibility manifest is generated with a SHA-256 checksum. It is a content manifest, not a claim that source data remain available or that an analysis is scientifically valid. Snapshot bytes, analysis code version, dependency lockfile, parameters, environment and source licences must be preserved before an end-to-end reproducibility claim can be made.

## 4. Scientific and commercial safeguards

- A reported value is not necessarily complete or accurate.
- Estimated/modelled/synthetic evidence remains explicitly labelled.
- No causal, clinical, diagnostic or predictive validity is inferred from artifact existence.
- A source with an unverified licence remains unverified; manifest creation does not authorize commercial use.
- Do not publish a report until a reviewer, methods review, source-license review and disclosure process are defined.

## 5. Not implemented in this PR

No tenant tables, migrations, persistent event store, invitation email, session authentication, workspace API, report publishing workflow, billing, payment processing, Neon access, production writes, paid dependencies or deployment.
