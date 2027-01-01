# Research review, versioning and controlled publication

**Status: pure domain foundations. No database persistence, API routes, email delivery or production publication is enabled.**

## Immutable research versions

Each version is bound to one artifact and organization, has a contiguous version number, points to the previous manifest checksum, and records a methodology checksum plus sorted evidence fingerprints. The validator rejects cross-organization histories, broken parent links, duplicate manifests, malformed digests and time reversal. The comparison helper reports evidence additions/removals and methodology changes; it does not claim that a changed analysis is scientifically better.

## Review workflow

A review is bound to the exact artifact version and manifest digest. A review against an older manifest is stale and cannot approve a later edit. Decisions are approved, changes requested or rejected, with controlled rationale codes rather than arbitrary free text. Approval cannot carry blocking rationale. The caller must enforce reviewer authorization and persist review transitions atomically.

## Controlled publication

Publication requires:
- an approved review for the exact immutable version;
- a different publisher and reviewer (four-eyes separation);
- publication time no earlier than review time;
- explicit methodology, evidence-type, coverage and limitations disclosures;
- valid source-license statuses.

Public publication fails closed unless every source is explicitly marked `verified`. Internal publication may retain unverified or restricted sources but must preserve their status. This code does not determine whether a license is legally sufficient; source-by-source human review remains mandatory.

## Production gates not implemented

No authentication, RBAC middleware integration, tenant database, durable version store, concurrent version allocation, transactional publication, public report endpoint, takedown process, email notifications, payment, billing, Neon access, migration or deployment is included. Production adoption requires database uniqueness/locking, authorization checks at every route, audit-event persistence, retention and takedown policies, accessibility review, and legal/source-license sign-off.
