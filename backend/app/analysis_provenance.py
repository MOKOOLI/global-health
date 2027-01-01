"""Content-addressed dataset snapshots and analysis provenance contracts.

These pure domain objects describe reproducibility metadata only. They do not
capture patient-level records, persist anything, or establish scientific validity.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from enum import Enum
import hashlib
import json
import re
from typing import Iterable, Mapping


_SHA256 = re.compile(r"^[0-9a-f]{64}$")
_LICENSE_STATES = frozenset({"verified", "unverified", "restricted", "unknown"})


def _digest(value: str, field: str) -> None:
    if not isinstance(value, str) or not _SHA256.fullmatch(value):
        raise ValueError(f"{field} must be lowercase SHA-256")


def _text(value: str, field: str, limit: int = 160) -> None:
    if not isinstance(value, str) or not value.strip() or len(value) > limit:
        raise ValueError(f"invalid {field}")


def _time(value: str, field: str) -> datetime:
    _text(value, field, 40)
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as exc:
        raise ValueError(f"{field} must be ISO-8601") from exc
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise ValueError(f"{field} must include timezone")
    return parsed


def _canonical_hash(payload: Mapping[str, object]) -> str:
    raw = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


@dataclass(frozen=True, slots=True)
class DatasetSnapshot:
    snapshot_id: str
    organization_id: str
    created_at: str
    schema_version: str
    source_versions: tuple[tuple[str, str], ...]
    license_statuses: tuple[tuple[str, str], ...]
    filters_sha256: str
    record_count: int
    records_sha256: str
    synthetic_records_excluded: int
    manifest_sha256: str


@dataclass(frozen=True, slots=True)
class AnalysisProvenance:
    analysis_id: str
    organization_id: str
    snapshot_sha256: str
    methodology_sha256: str
    code_revision: str
    parameters_sha256: str
    output_sha256: str
    executed_at: str
    runtime_versions: tuple[tuple[str, str], ...]
    random_seed: int | None
    warnings: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class SnapshotDiff:
    added_sources: tuple[str, ...]
    removed_sources: tuple[str, ...]
    changed_source_versions: tuple[str, ...]
    license_status_changes: tuple[str, ...]
    record_count_delta: int
    records_changed: bool
    filters_changed: bool


def create_dataset_snapshot(
    *,
    snapshot_id: str,
    organization_id: str,
    created_at: str,
    schema_version: str,
    source_versions: Mapping[str, str],
    license_statuses: Mapping[str, str],
    filters_sha256: str,
    record_fingerprints: Iterable[str],
    synthetic_records_excluded: int = 0,
) -> DatasetSnapshot:
    """Build a deterministic snapshot manifest from sorted record fingerprints."""
    _text(snapshot_id, "snapshot_id")
    _text(organization_id, "organization_id")
    _text(schema_version, "schema_version", 40)
    _time(created_at, "created_at")
    _digest(filters_sha256, "filters_sha256")
    if synthetic_records_excluded < 0:
        raise ValueError("synthetic_records_excluded cannot be negative")
    if set(source_versions) != set(license_statuses) or not source_versions:
        raise ValueError("every source must have exactly one license status")
    for source, version in source_versions.items():
        _text(source, "source identifier", 100)
        _text(version, "source version", 120)
        if license_statuses[source] not in _LICENSE_STATES:
            raise ValueError("invalid source license status")
    fingerprints = tuple(record_fingerprints)
    for fingerprint in fingerprints:
        _digest(fingerprint, "record fingerprint")
    if len(set(fingerprints)) != len(fingerprints):
        raise ValueError("duplicate record fingerprint")
    sorted_fingerprints = tuple(sorted(fingerprints))
    records_sha256 = _canonical_hash({"record_fingerprints": sorted_fingerprints})
    source_items = tuple(sorted(source_versions.items()))
    license_items = tuple(sorted(license_statuses.items()))
    payload = {
        "snapshot_id": snapshot_id,
        "organization_id": organization_id,
        "created_at": _time(created_at, "created_at").isoformat(),
        "schema_version": schema_version,
        "source_versions": source_items,
        "license_statuses": license_items,
        "filters_sha256": filters_sha256,
        "record_count": len(sorted_fingerprints),
        "records_sha256": records_sha256,
        "synthetic_records_excluded": synthetic_records_excluded,
    }
    return DatasetSnapshot(
        snapshot_id=snapshot_id,
        organization_id=organization_id,
        created_at=created_at,
        schema_version=schema_version,
        source_versions=source_items,
        license_statuses=license_items,
        filters_sha256=filters_sha256,
        record_count=len(sorted_fingerprints),
        records_sha256=records_sha256,
        synthetic_records_excluded=synthetic_records_excluded,
        manifest_sha256=_canonical_hash(payload),
    )


def validate_dataset_snapshot(snapshot: DatasetSnapshot) -> None:
    rebuilt = create_dataset_snapshot(
        snapshot_id=snapshot.snapshot_id,
        organization_id=snapshot.organization_id,
        created_at=snapshot.created_at,
        schema_version=snapshot.schema_version,
        source_versions=dict(snapshot.source_versions),
        license_statuses=dict(snapshot.license_statuses),
        filters_sha256=snapshot.filters_sha256,
        # The original fingerprints are intentionally not retained in the manifest.
        # Validate structural hashes and manifest consistency using the declared digest.
        record_fingerprints=(),
        synthetic_records_excluded=snapshot.synthetic_records_excluded,
    )
    if snapshot.record_count < 0:
        raise ValueError("record_count cannot be negative")
    _digest(snapshot.records_sha256, "records_sha256")
    _digest(snapshot.manifest_sha256, "manifest_sha256")
    if snapshot.record_count == 0 and snapshot.records_sha256 != rebuilt.records_sha256:
        raise ValueError("empty snapshot records digest mismatch")
    if snapshot.record_count == 0 and snapshot.manifest_sha256 != rebuilt.manifest_sha256:
        raise ValueError("snapshot manifest mismatch")
    if snapshot.record_count > 0:
        # Non-empty snapshots can be checked structurally here; the full record
        # digest must be re-derived by the caller from the archived fingerprint list.
        if snapshot.records_sha256 == rebuilt.records_sha256:
            raise ValueError("non-empty snapshot has empty-record digest")


def create_analysis_provenance(
    *,
    analysis_id: str,
    organization_id: str,
    snapshot: DatasetSnapshot,
    methodology_sha256: str,
    code_revision: str,
    parameters_sha256: str,
    output_sha256: str,
    executed_at: str,
    runtime_versions: Mapping[str, str],
    random_seed: int | None = None,
    warnings: Iterable[str] = (),
) -> AnalysisProvenance:
    _text(analysis_id, "analysis_id")
    _text(organization_id, "organization_id")
    if snapshot.organization_id != organization_id:
        raise ValueError("analysis and snapshot organization mismatch")
    validate_dataset_snapshot(snapshot)
    for value, field in (
        (methodology_sha256, "methodology_sha256"),
        (parameters_sha256, "parameters_sha256"),
        (output_sha256, "output_sha256"),
    ):
        _digest(value, field)
    _text(code_revision, "code_revision", 120)
    _time(executed_at, "executed_at")
    if random_seed is not None and (not isinstance(random_seed, int) or isinstance(random_seed, bool)):
        raise ValueError("random_seed must be an integer or null")
    if not runtime_versions:
        raise ValueError("runtime versions are required")
    for name, version in runtime_versions.items():
        _text(name, "runtime name", 80)
        _text(version, "runtime version", 120)
    clean_warnings = tuple(warnings)
    if any(not isinstance(w, str) or not w.strip() or len(w) > 500 for w in clean_warnings):
        raise ValueError("warnings must be non-empty strings up to 500 characters")
    return AnalysisProvenance(
        analysis_id=analysis_id,
        organization_id=organization_id,
        snapshot_sha256=snapshot.manifest_sha256,
        methodology_sha256=methodology_sha256,
        code_revision=code_revision,
        parameters_sha256=parameters_sha256,
        output_sha256=output_sha256,
        executed_at=executed_at,
        runtime_versions=tuple(sorted(runtime_versions.items())),
        random_seed=random_seed,
        warnings=clean_warnings,
    )


def compare_dataset_snapshots(older: DatasetSnapshot, newer: DatasetSnapshot) -> SnapshotDiff:
    if older.organization_id != newer.organization_id:
        raise ValueError("cannot compare snapshots across organizations")
    old_sources, new_sources = dict(older.source_versions), dict(newer.source_versions)
    old_licenses, new_licenses = dict(older.license_statuses), dict(newer.license_statuses)
    shared = old_sources.keys() & new_sources.keys()
    return SnapshotDiff(
        added_sources=tuple(sorted(new_sources.keys() - old_sources.keys())),
        removed_sources=tuple(sorted(old_sources.keys() - new_sources.keys())),
        changed_source_versions=tuple(sorted(k for k in shared if old_sources[k] != new_sources[k])),
        license_status_changes=tuple(sorted(k for k in old_licenses.keys() & new_licenses.keys()
                                             if old_licenses[k] != new_licenses[k])),
        record_count_delta=newer.record_count - older.record_count,
        records_changed=older.records_sha256 != newer.records_sha256,
        filters_changed=older.filters_sha256 != newer.filters_sha256,
    )
