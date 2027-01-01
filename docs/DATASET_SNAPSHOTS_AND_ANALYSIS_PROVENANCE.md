# Dataset snapshots and analysis provenance

**Status: pure, non-persistent contracts.** This change does not create database tables, API routes, execute analytical jobs, or store raw epidemiological records.

## Dataset snapshots

A snapshot manifest binds:
- organization and snapshot identity;
- schema version and capture timestamp;
- source identifiers and provider dataset versions;
- source-by-source license status;
- canonical filter digest;
- record count and digest of sorted record fingerprints;
- count of excluded synthetic records.

Record fingerprints are content identifiers supplied by a trusted snapshot builder. The module does not read source tables or assume that an identifier is a safe substitute for an archived dataset. The original fingerprint list must be retained by the caller if full digest re-verification is required.

## Analysis provenance

Each run record binds one exact snapshot manifest, methodology digest, code revision, parameter digest, output digest, timestamp, runtime versions, optional random seed and bounded warnings. This supports audit and replay planning; it does not prove that a computation is correct, clinically valid, unbiased or deterministic.

Do not place API keys, credentials, patient-level data, raw URLs with query strings, or arbitrary request payloads in provenance fields. Digests are not anonymization if the underlying input space is guessable.

## Snapshot comparison

The comparison reports source additions/removals, provider version changes, license status changes, record-count delta, record-content change and filter change. It does not interpret the epidemiological meaning of those changes.

## Production requirements

A production implementation still needs authorized source extraction, deterministic canonicalization, durable immutable storage, atomic manifest writes, tenant authorization on every access, retention and deletion policy, signed/anchored manifests, export controls, source licensing review, and operational monitoring. None of these are enabled here. No Neon database, billing, payment, external service or deployment is used.
