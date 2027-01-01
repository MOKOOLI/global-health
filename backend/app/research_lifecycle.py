"""Review, immutable version and controlled publication domain primitives.

Pure functions only: callers own persistence, authorization, atomicity and HTTP delivery.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from enum import Enum
import hashlib
import re
from typing import Iterable


_SHA256 = re.compile(r"^[0-9a-f]{64}$")
_REVIEW_CODES = frozenset({
    "methods_clear", "evidence_sufficient", "limitations_disclosed",
    "coverage_explained", "license_checked", "needs_method_revision",
    "needs_evidence", "policy_rejected",
})
_REQUIRED_DISCLOSURES = frozenset({
    "methodology", "evidence_types", "coverage", "limitations",
})


class ReviewDecision(str, Enum):
    APPROVED = "approved"
    CHANGES_REQUESTED = "changes_requested"
    REJECTED = "rejected"


class PublicationAudience(str, Enum):
    INTERNAL = "internal"
    PUBLIC = "public"


@dataclass(frozen=True, slots=True)
class ArtifactVersion:
    artifact_id: str
    organization_id: str
    version_number: int
    parent_manifest_sha256: str | None
    manifest_sha256: str
    methodology_sha256: str
    evidence_fingerprints: tuple[str, ...]
    created_at: str
    created_by: str
    change_summary: str


@dataclass(frozen=True, slots=True)
class ReviewRecord:
    review_id: str
    artifact_id: str
    version_number: int
    manifest_sha256: str
    reviewer_id: str
    decision: ReviewDecision
    rationale_codes: tuple[str, ...]
    reviewed_at: str


@dataclass(frozen=True, slots=True)
class PublicationRecord:
    artifact_id: str
    version_number: int
    manifest_sha256: str
    audience: PublicationAudience
    publisher_id: str
    published_at: str
    disclosures: tuple[str, ...]
    license_statuses: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class VersionComparison:
    from_version: int
    to_version: int
    added_evidence: tuple[str, ...]
    removed_evidence: tuple[str, ...]
    methodology_changed: bool


def _required(value: str, field: str, limit: int = 160) -> None:
    if not isinstance(value, str) or not value.strip() or len(value) > limit:
        raise ValueError(f"invalid {field}")


def _timestamp(value: str, field: str) -> datetime:
    _required(value, field, 40)
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as exc:
        raise ValueError(f"{field} must be ISO-8601") from exc
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise ValueError(f"{field} must include timezone")
    return parsed


def _digest(value: str, field: str) -> None:
    if not isinstance(value, str) or not _SHA256.fullmatch(value):
        raise ValueError(f"{field} must be lowercase SHA-256")


def validate_version_history(versions: Iterable[ArtifactVersion]) -> bool:
    """Validate a complete ordered chain; an empty history is valid."""
    items = tuple(versions)
    if not items:
        return True
    first = items[0]
    _required(first.artifact_id, "artifact_id")
    _required(first.organization_id, "organization_id")
    previous_manifest = None
    previous_time = None
    seen_manifests: set[str] = set()
    for expected_number, version in enumerate(items, start=1):
        if version.artifact_id != first.artifact_id or version.organization_id != first.organization_id:
            raise ValueError("version history crosses artifact or organization boundary")
        if version.version_number != expected_number:
            raise ValueError("version numbers must be contiguous and ordered")
        if version.parent_manifest_sha256 != previous_manifest:
            raise ValueError("version parent manifest does not match previous version")
        _digest(version.manifest_sha256, "manifest_sha256")
        _digest(version.methodology_sha256, "methodology_sha256")
        if version.manifest_sha256 in seen_manifests:
            raise ValueError("duplicate manifest in version history")
        seen_manifests.add(version.manifest_sha256)
        _required(version.created_by, "created_by")
        _required(version.change_summary, "change_summary", 1000)
        current_time = _timestamp(version.created_at, "created_at")
        if previous_time is not None and current_time < previous_time:
            raise ValueError("version timestamps must be non-decreasing")
        if len(set(version.evidence_fingerprints)) != len(version.evidence_fingerprints):
            raise ValueError("duplicate evidence fingerprint")
        for fingerprint in version.evidence_fingerprints:
            _digest(fingerprint, "evidence_fingerprint")
        previous_manifest = version.manifest_sha256
        previous_time = current_time
    return True


def compare_versions(older: ArtifactVersion, newer: ArtifactVersion) -> VersionComparison:
    if older.artifact_id != newer.artifact_id or older.organization_id != newer.organization_id:
        raise ValueError("cannot compare versions across artifacts or organizations")
    if newer.version_number <= older.version_number:
        raise ValueError("newer version must have a greater version number")
    old_set, new_set = set(older.evidence_fingerprints), set(newer.evidence_fingerprints)
    return VersionComparison(
        from_version=older.version_number,
        to_version=newer.version_number,
        added_evidence=tuple(sorted(new_set - old_set)),
        removed_evidence=tuple(sorted(old_set - new_set)),
        methodology_changed=older.methodology_sha256 != newer.methodology_sha256,
    )


def validate_review(review: ReviewRecord, version: ArtifactVersion) -> None:
    _required(review.review_id, "review_id")
    _required(review.reviewer_id, "reviewer_id")
    if review.artifact_id != version.artifact_id or review.version_number != version.version_number:
        raise ValueError("review does not target this artifact version")
    if review.manifest_sha256 != version.manifest_sha256:
        raise ValueError("review is stale: manifest changed")
    if not isinstance(review.decision, ReviewDecision):
        raise ValueError("invalid review decision")
    if not review.rationale_codes or any(code not in _REVIEW_CODES for code in review.rationale_codes):
        raise ValueError("invalid review rationale codes")
    if len(set(review.rationale_codes)) != len(review.rationale_codes):
        raise ValueError("duplicate review rationale code")
    if review.decision == ReviewDecision.APPROVED and any(
        code.startswith("needs_") or code == "policy_rejected" for code in review.rationale_codes
    ):
        raise ValueError("approval cannot contain blocking rationale")
    if review.decision != ReviewDecision.APPROVED and not any(
        code.startswith("needs_") or code == "policy_rejected" for code in review.rationale_codes
    ):
        raise ValueError("non-approval requires a blocking rationale")
    if _timestamp(review.reviewed_at, "reviewed_at") < _timestamp(version.created_at, "created_at"):
        raise ValueError("review cannot precede version creation")


def publish_version(
    version: ArtifactVersion,
    review: ReviewRecord,
    *,
    publisher_id: str,
    published_at: str,
    audience: PublicationAudience,
    disclosures: tuple[str, ...],
    license_statuses: tuple[str, ...],
) -> PublicationRecord:
    """Build a publication record only after exact-version review and disclosure checks."""
    validate_review(review, version)
    if review.decision != ReviewDecision.APPROVED:
        raise ValueError("only an approved version can be published")
    _required(publisher_id, "publisher_id")
    if publisher_id == review.reviewer_id:
        raise ValueError("publisher and reviewer must be different people")
    publication_time = _timestamp(published_at, "published_at")
    if publication_time < _timestamp(review.reviewed_at, "reviewed_at"):
        raise ValueError("publication cannot precede review")
    if not isinstance(audience, PublicationAudience):
        raise ValueError("invalid publication audience")
    disclosure_set = set(disclosures)
    if len(disclosure_set) != len(disclosures) or not _REQUIRED_DISCLOSURES.issubset(disclosure_set):
        raise ValueError("required research disclosures are missing or duplicated")
    allowed_licenses = {"verified", "unverified", "restricted", "unknown"}
    if not license_statuses or any(status not in allowed_licenses for status in license_statuses):
        raise ValueError("invalid or missing source license status")
    if audience == PublicationAudience.PUBLIC and any(
        status != "verified" for status in license_statuses
    ):
        raise ValueError("public publication blocked until every source license is verified")
    return PublicationRecord(
        artifact_id=version.artifact_id,
        version_number=version.version_number,
        manifest_sha256=version.manifest_sha256,
        audience=audience,
        publisher_id=publisher_id,
        published_at=publication_time.isoformat().replace("+00:00", "Z"),
        disclosures=tuple(sorted(disclosure_set)),
        license_statuses=tuple(sorted(set(license_statuses))),
    )
