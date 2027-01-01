"""Explainable operational source-quality assessment.

Scores describe metadata and operational readiness only. They are not measures
of epidemiological validity, clinical validity, representativeness, or bias.
Licensing is an independent publication gate and never contributes to scores.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from enum import Enum
import hashlib
import json
import math
from typing import Optional


class OperationalStatus(str, Enum):
    READY = "ready"
    REVIEW = "review"
    EXCLUDED = "excluded"


class LicenseStatus(str, Enum):
    VERIFIED = "verified"
    UNVERIFIED = "unverified"
    RESTRICTED = "restricted"
    UNKNOWN = "unknown"


@dataclass(frozen=True, slots=True)
class SourceQualityInput:
    source_id: str
    source_kind: str  # surveillance | non_surveillance
    evaluated_at: str
    last_observed_at: str
    observed_weeks: int
    window_weeks: int
    longest_gap_weeks: int
    imputed_weeks: int
    synthetic: bool
    provider_identity_present: bool
    dataset_version_present: bool
    methodology_present: bool
    retrieval_timestamp_present: bool
    terms_url_present: bool
    license_status: LicenseStatus


@dataclass(frozen=True, slots=True)
class QualityDimension:
    score: Optional[int]
    label: str
    explanation: str


@dataclass(frozen=True, slots=True)
class SourceQualityAssessment:
    source_id: str
    status: OperationalStatus
    provenance: QualityDimension
    freshness: QualityDimension
    temporal_coverage: QualityDimension
    continuity: QualityDimension
    license_status: LicenseStatus
    public_license_cleared: bool
    reasons: tuple[str, ...]
    assessment_sha256: str


def _parse_utc(value: str, field: str) -> datetime:
    if not isinstance(value, str) or not value.strip() or len(value) > 40:
        raise ValueError(f"{field} must be an ISO-8601 timestamp")
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as exc:
        raise ValueError(f"{field} must be an ISO-8601 timestamp") from exc
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise ValueError(f"{field} must include a timezone")
    return parsed.astimezone(timezone.utc)


def _validate(source: SourceQualityInput) -> tuple[datetime, datetime]:
    if not isinstance(source, SourceQualityInput):
        raise ValueError("source must be SourceQualityInput")
    if not isinstance(source.source_id, str) or not source.source_id.strip() or len(source.source_id) > 128:
        raise ValueError("invalid source_id")
    if source.source_kind not in {"surveillance", "non_surveillance"}:
        raise ValueError("invalid source_kind")
    for field in ("observed_weeks", "window_weeks", "longest_gap_weeks", "imputed_weeks"):
        value = getattr(source, field)
        if not isinstance(value, int) or isinstance(value, bool) or value < 0:
            raise ValueError(f"{field} must be a non-negative integer")
    if source.window_weeks == 0:
        raise ValueError("window_weeks must be positive")
    if source.observed_weeks > source.window_weeks:
        raise ValueError("observed_weeks cannot exceed window_weeks")
    if source.longest_gap_weeks > source.window_weeks:
        raise ValueError("longest_gap_weeks cannot exceed window_weeks")
    if source.imputed_weeks > source.window_weeks:
        raise ValueError("imputed_weeks cannot exceed window_weeks")
    if not isinstance(source.synthetic, bool):
        raise ValueError("synthetic must be boolean")
    for field in (
        "provider_identity_present", "dataset_version_present",
        "methodology_present", "retrieval_timestamp_present", "terms_url_present",
    ):
        if not isinstance(getattr(source, field), bool):
            raise ValueError(f"{field} must be boolean")
    if not isinstance(source.license_status, LicenseStatus):
        raise ValueError("invalid license_status")
    evaluated = _parse_utc(source.evaluated_at, "evaluated_at")
    observed = _parse_utc(source.last_observed_at, "last_observed_at")
    if observed > evaluated:
        raise ValueError("last_observed_at cannot be in the future")
    return evaluated, observed


def _dimension(score: int, label: str, explanation: str) -> QualityDimension:
    return QualityDimension(max(0, min(100, int(score))), label, explanation)


def assess_source_quality(source: SourceQualityInput) -> SourceQualityAssessment:
    """Return transparent operational dimensions and independent hard gates."""
    evaluated, observed = _validate(source)
    completeness = (
        source.provider_identity_present,
        source.dataset_version_present,
        source.methodology_present,
        source.retrieval_timestamp_present,
        source.terms_url_present,
    )
    present = sum(completeness)
    provenance_score = round(100 * present / len(completeness))
    provenance = _dimension(
        provenance_score,
        "complete" if present == 5 else "partial",
        f"{present} of 5 provenance fields are present.",
    )

    age_days = max(0, (evaluated - observed).total_seconds() / 86400)
    if age_days <= 7:
        freshness_score, freshness_label = 100, "fresh"
    elif age_days <= 14:
        freshness_score, freshness_label = 80, "recent"
    elif age_days <= 21:
        freshness_score, freshness_label = 60, "aging"
    elif age_days <= 35:
        freshness_score, freshness_label = 30, "stale"
    else:
        freshness_score, freshness_label = 0, "very_stale"
    freshness = _dimension(
        freshness_score, freshness_label,
        f"Latest observation is {age_days:.1f} days old.",
    )

    reasons: list[str] = []
    if source.synthetic:
        reasons.append("synthetic_source")
    if source.imputed_weeks:
        reasons.append("imputed_weeks_present")

    if source.source_kind == "surveillance":
        if source.window_weeks != 26:
            reasons.append("surveillance_window_not_26_weeks")
        coverage = source.observed_weeks / 26 if source.window_weeks == 26 else 0.0
        coverage_score = round(min(100.0, coverage / 0.70 * 100))
        temporal = _dimension(
            coverage_score,
            "eligible_coverage" if source.observed_weeks >= 8 and coverage >= 0.70 else "low_coverage",
            f"{source.observed_weeks} observed weeks in a 26-week window ({coverage:.1%}).",
        )
        if source.observed_weeks < 8 or coverage < 0.70:
            reasons.append("surveillance_coverage_below_threshold")
        if source.longest_gap_weeks > 0:
            continuity_score = round(max(0, 100 - source.longest_gap_weeks * 12.5))
            continuity_label = "continuous" if source.longest_gap_weeks <= 2 else "gaps_present"
        else:
            continuity_score, continuity_label = 100, "continuous"
        continuity = _dimension(
            continuity_score, continuity_label,
            f"Longest consecutive observation gap is {source.longest_gap_weeks} weeks.",
        )
        if source.longest_gap_weeks > 4:
            reasons.append("long_observation_gap")
    else:
        temporal = QualityDimension(None, "not_applicable", "The surveillance coverage threshold does not apply.")
        continuity = QualityDimension(None, "not_applicable", "Surveillance continuity scoring does not apply.")

    if present < 5:
        reasons.append("provenance_incomplete")
    if age_days > 21:
        reasons.append("source_stale")
    if source.synthetic or (source.source_kind == "surveillance" and (
        source.window_weeks != 26 or source.observed_weeks < 8
        or source.observed_weeks / 26 < 0.70 or source.imputed_weeks > 0
    )):
        status = OperationalStatus.EXCLUDED
    elif (
        present < 5 or age_days > 21
        or (source.source_kind == "surveillance" and source.longest_gap_weeks > 4)
        or (source.source_kind == "surveillance" and source.imputed_weeks > 0)
    ):
        status = OperationalStatus.REVIEW
    else:
        status = OperationalStatus.READY

    # License is deliberately not included in any dimension or operational score.
    public_cleared = source.license_status == LicenseStatus.VERIFIED
    payload = {
        "source_id": source.source_id,
        "status": status.value,
        "provenance": provenance.score,
        "freshness": freshness.score,
        "temporal_coverage": temporal.score,
        "continuity": continuity.score,
        "license_status": source.license_status.value,
        "public_license_cleared": public_cleared,
        "reasons": sorted(set(reasons)),
    }
    digest = hashlib.sha256(
        json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()
    return SourceQualityAssessment(
        source_id=source.source_id,
        status=status,
        provenance=provenance,
        freshness=freshness,
        temporal_coverage=temporal,
        continuity=continuity,
        license_status=source.license_status,
        public_license_cleared=public_cleared,
        reasons=tuple(sorted(set(reasons))),
        assessment_sha256=digest,
    )
