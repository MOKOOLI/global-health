"""Portable domain contracts for reproducible research workspaces and reports."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from urllib.parse import urlsplit
from enum import Enum
import hashlib
import json
import re
from typing import Iterable


class EvidenceKind(str, Enum):
    REPORTED = "reported"
    ESTIMATED = "estimated"
    MODELLED = "modelled"
    SYNTHETIC = "synthetic"


class ArtifactStatus(str, Enum):
    DRAFT = "draft"
    REVIEWED = "reviewed"
    PUBLISHED = "published"
    ARCHIVED = "archived"


@dataclass(frozen=True, slots=True)
class SourceReference:
    source_code: str
    dataset_version: str
    retrieved_at: str
    url: str
    license_status: str


@dataclass(frozen=True, slots=True)
class EvidenceReference:
    evidence_id: str
    kind: EvidenceKind
    source: SourceReference
    coverage_note: str
    limitations: str


@dataclass(frozen=True, slots=True)
class ResearchArtifact:
    artifact_id: str
    organization_id: str
    title: str
    locale: str
    status: ArtifactStatus
    created_at: str
    updated_at: str
    methodology: str
    evidence: tuple[EvidenceReference, ...]
    snapshot_sha256: str | None = None


def _required(value: str, field: str, limit: int) -> None:
    if not isinstance(value, str) or not value.strip() or len(value) > limit:
        raise ValueError(f"invalid {field}")


def validate_source_reference(source: SourceReference) -> None:
    _required(source.source_code, "source_code", 80)
    _required(source.dataset_version, "dataset_version", 120)
    _required(source.retrieved_at, "retrieved_at", 40)
    _required(source.url, "url", 1000)
    _required(source.license_status, "license_status", 80)
    parsed_url = urlsplit(source.url)
    if parsed_url.scheme != "https" or not parsed_url.hostname or parsed_url.username or parsed_url.password:
        raise ValueError("source URL must be a credential-free HTTPS URL")
    if source.license_status not in {"verified", "unverified", "restricted", "unknown"}:
        raise ValueError("invalid license status")
    try:
        stamp = datetime.fromisoformat(source.retrieved_at.replace("Z", "+00:00"))
    except ValueError as exc:
        raise ValueError("retrieved_at must be ISO-8601") from exc
    if stamp.tzinfo is None or stamp.utcoffset() is None:
        raise ValueError("retrieved_at must include timezone")


def validate_artifact(artifact: ResearchArtifact) -> None:
    _required(artifact.artifact_id, "artifact_id", 100)
    _required(artifact.organization_id, "organization_id", 100)
    _required(artifact.title, "title", 300)
    _required(artifact.methodology, "methodology", 10000)
    if artifact.locale not in {"en", "fa"}:
        raise ValueError("locale must be en or fa")
    parsed_times = []
    for field in (artifact.created_at, artifact.updated_at):
        try:
            parsed = datetime.fromisoformat(field.replace("Z", "+00:00"))
        except (ValueError, AttributeError) as exc:
            raise ValueError("artifact timestamps must be ISO-8601") from exc
        if parsed.tzinfo is None or parsed.utcoffset() is None:
            raise ValueError("artifact timestamps must include timezone")
        parsed_times.append(parsed)
    if not isinstance(artifact.status, ArtifactStatus):
        raise ValueError("invalid artifact status")
    if parsed_times[1] < parsed_times[0]:
        raise ValueError("updated_at cannot precede created_at")
    if not artifact.evidence:
        raise ValueError("research artifact requires at least one evidence reference")
    ids: set[str] = set()
    for item in artifact.evidence:
        if not isinstance(item.kind, EvidenceKind):
            raise ValueError("invalid evidence kind")
        _required(item.evidence_id, "evidence_id", 100)
        _required(item.coverage_note, "coverage_note", 1000)
        _required(item.limitations, "limitations", 3000)
        if item.evidence_id in ids:
            raise ValueError("duplicate evidence_id")
        ids.add(item.evidence_id)
        validate_source_reference(item.source)
    if artifact.snapshot_sha256 is not None and not re.fullmatch(r"[0-9a-f]{64}", artifact.snapshot_sha256):
        raise ValueError("snapshot_sha256 must be lowercase SHA-256")


def evidence_summary(evidence: Iterable[EvidenceReference]) -> dict[str, int]:
    counts = {kind.value: 0 for kind in EvidenceKind}
    for item in evidence:
        counts[item.kind.value] += 1
    return counts


def reproducibility_manifest(artifact: ResearchArtifact) -> dict[str, object]:
    """Produce a deterministic manifest; excludes secrets and arbitrary user payloads."""
    validate_artifact(artifact)
    sources = sorted(
        ({
            "evidence_id": item.evidence_id,
            "kind": item.kind.value,
            "source_code": item.source.source_code,
            "dataset_version": item.source.dataset_version,
            "retrieved_at": item.source.retrieved_at,
            "url": item.source.url,
            "license_status": item.source.license_status,
            "coverage_note": item.coverage_note,
            "limitations": item.limitations,
        } for item in artifact.evidence),
        key=lambda row: (row["source_code"], row["evidence_id"]),
    )
    manifest: dict[str, object] = {
        "schema_version": "1",
        "artifact_id": artifact.artifact_id,
        "organization_id": artifact.organization_id,
        "title": artifact.title,
        "locale": artifact.locale,
        "methodology": artifact.methodology,
        "created_at": artifact.created_at,
        "updated_at": artifact.updated_at,
        "evidence": sources,
        "evidence_summary": evidence_summary(artifact.evidence),
        "snapshot_sha256": artifact.snapshot_sha256,
    }
    canonical = json.dumps(manifest, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    manifest["manifest_sha256"] = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
    return manifest
