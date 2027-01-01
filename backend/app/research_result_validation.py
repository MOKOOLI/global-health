"""Fail-closed validation contracts for research execution outputs.

Pure domain validation only. This module does not inspect files, run analyses,
certify scientific validity, or publish results.
"""
from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from datetime import datetime
import hashlib
import json
import re
from typing import Iterable

from app.research_execution import ExecutionJob, JobState, validate_job_spec

_SHA256 = re.compile(r"^[0-9a-f]{64}$")
_TOKEN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.:-]{0,127}$")
_ALLOWED_FORMATS = frozenset({"csv", "json", "parquet", "png", "svg", "pdf", "xlsx"})
_ALLOWED_LICENSES = frozenset({"verified", "unverified", "restricted", "unknown"})


class ClaimScope(str, Enum):
    DESCRIPTIVE = "descriptive"
    EXPLORATORY = "exploratory"
    PREDICTIVE = "predictive"
    CLINICAL_DECISION = "clinical_decision"


class GateStatus(str, Enum):
    ACCEPTED = "accepted"
    BLOCKED = "blocked"


@dataclass(frozen=True, slots=True)
class ResultEvidence:
    evidence_id: str
    source_code: str
    dataset_version: str
    evidence_kind: str
    license_status: str
    observed_weeks: int
    coverage_fraction: float
    window_weeks: int
    surveillance_series: bool
    synthetic: bool
    imputed_weeks: int
    description: str


@dataclass(frozen=True, slots=True)
class OutputFile:
    output_id: str
    filename: str
    format: str
    media_type: str
    sha256: str
    size_bytes: int


@dataclass(frozen=True, slots=True)
class ResearchResult:
    result_id: str
    organization_id: str
    job_id: str
    job_spec_sha256: str
    dataset_snapshot_sha256: str
    methodology_sha256: str
    parameters_sha256: str
    result_sha256: str
    output_manifest_sha256: str
    generated_at: str
    claim_scope: ClaimScope
    locale: str
    summary: str
    methodology_disclosure: str
    limitations: str
    uncertainty_disclosure: str
    evidence: tuple[ResultEvidence, ...]
    outputs: tuple[OutputFile, ...]


@dataclass(frozen=True, slots=True)
class ValidationIssue:
    code: str
    field: str
    detail: str


@dataclass(frozen=True, slots=True)
class ResultGateReport:
    status: GateStatus
    result_id: str
    result_sha256: str
    issues: tuple[ValidationIssue, ...]
    evidence_count: int
    output_count: int
    total_output_bytes: int


def _required(value: str, field: str, maximum: int) -> None:
    if not isinstance(value, str) or not value.strip() or len(value) > maximum:
        raise ValueError(f"invalid {field}")


def _token(value: str, field: str) -> None:
    if not isinstance(value, str) or not _TOKEN.fullmatch(value):
        raise ValueError(f"invalid {field}")


def _digest(value: str, field: str) -> None:
    if not isinstance(value, str) or not _SHA256.fullmatch(value):
        raise ValueError(f"{field} must be lowercase SHA-256")


def _timestamp(value: str) -> datetime:
    _required(value, "generated_at", 40)
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as exc:
        raise ValueError("generated_at must be ISO-8601") from exc
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise ValueError("generated_at must include timezone")
    return parsed


def output_manifest_digest(outputs: Iterable[OutputFile]) -> str:
    """Stable digest of output descriptors; file bytes must be hashed by the caller."""
    rows = []
    for item in outputs:
        rows.append({
            "output_id": item.output_id, "filename": item.filename,
            "format": item.format, "media_type": item.media_type,
            "sha256": item.sha256, "size_bytes": item.size_bytes,
        })
    rows.sort(key=lambda row: (row["output_id"], row["filename"]))
    encoded = json.dumps(rows, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(encoded.encode("utf-8")).hexdigest()


def _validate_evidence(item: ResultEvidence) -> None:
    _token(item.evidence_id, "evidence_id")
    _token(item.source_code, "source_code")
    _required(item.dataset_version, "dataset_version", 120)
    _required(item.evidence_kind, "evidence_kind", 30)
    _required(item.description, "evidence description", 1000)
    if item.evidence_kind not in {"reported", "estimated", "modelled", "synthetic"}:
        raise ValueError("invalid evidence kind")
    if item.license_status not in _ALLOWED_LICENSES:
        raise ValueError("invalid evidence license status")
    for field, value in (("observed_weeks", item.observed_weeks),
                         ("window_weeks", item.window_weeks),
                         ("imputed_weeks", item.imputed_weeks)):
        if not isinstance(value, int) or isinstance(value, bool) or value < 0:
            raise ValueError(f"{field} must be a non-negative integer")
    if not isinstance(item.coverage_fraction, (int, float)) or isinstance(item.coverage_fraction, bool):
        raise ValueError("coverage_fraction must be numeric")
    if not 0 <= item.coverage_fraction <= 1:
        raise ValueError("coverage_fraction must be between 0 and 1")
    if not isinstance(item.synthetic, bool):
        raise ValueError("synthetic must be boolean")
    if not isinstance(item.surveillance_series, bool):
        raise ValueError("surveillance_series must be boolean")
    if item.synthetic and item.evidence_kind != "synthetic":
        raise ValueError("synthetic provenance must be labelled synthetic")
    if item.evidence_kind == "synthetic" and not item.synthetic:
        raise ValueError("synthetic evidence kind requires synthetic provenance")
    if item.imputed_weeks > 0 and item.observed_weeks + item.imputed_weeks > item.window_weeks:
        raise ValueError("observed and imputed weeks exceed the declared window")


def _validate_output(item: OutputFile, *, max_output_bytes: int) -> None:
    _token(item.output_id, "output_id")
    _required(item.filename, "filename", 240)
    if "/" in item.filename or "\\" in item.filename or item.filename in {".", ".."}:
        raise ValueError("output filename must be a basename")
    if item.format not in _ALLOWED_FORMATS:
        raise ValueError("unsupported output format")
    _required(item.media_type, "media_type", 120)
    _digest(item.sha256, "output sha256")
    if not isinstance(item.size_bytes, int) or isinstance(item.size_bytes, bool) or item.size_bytes < 0:
        raise ValueError("output size must be a non-negative integer")
    if item.size_bytes > max_output_bytes:
        raise ValueError("output exceeds execution resource budget")


def validate_research_result(
    result: ResearchResult,
    job: ExecutionJob,
    *,
    audience: str = "internal",
) -> ResultGateReport:
    """Validate exact job binding, provenance, evidence quality and export descriptors."""
    if not isinstance(job, ExecutionJob) or not validate_job_spec(job.spec):
        raise ValueError("a valid execution job is required")
    if job.state != JobState.SUCCEEDED or not job.result_sha256:
        raise ValueError("only a successfully completed job can produce a result")
    if not isinstance(result, ResearchResult):
        raise ValueError("invalid research result")
    if audience not in {"internal", "public"}:
        raise ValueError("audience must be internal or public")

    issues: list[ValidationIssue] = []

    def block(code: str, field: str, detail: str) -> None:
        issues.append(ValidationIssue(code, field, detail))

    for field in ("result_id", "organization_id", "job_id"):
        _token(getattr(result, field), field)
    for field in ("job_spec_sha256", "dataset_snapshot_sha256", "methodology_sha256",
                  "parameters_sha256", "result_sha256"):
        _digest(getattr(result, field), field)
    _timestamp(result.generated_at)
    if result.locale not in {"fa", "en"}:
        raise ValueError("locale must be fa or en")
    _required(result.summary, "summary", 5000)
    _required(result.methodology_disclosure, "methodology_disclosure", 5000)
    _required(result.limitations, "limitations", 5000)
    if not isinstance(result.uncertainty_disclosure, str) or len(result.uncertainty_disclosure) > 3000:
        raise ValueError("invalid uncertainty_disclosure")
    if not isinstance(result.claim_scope, ClaimScope):
        raise ValueError("invalid claim scope")

    bindings = (
        ("organization_id", result.organization_id, job.spec.organization_id),
        ("job_id", result.job_id, job.spec.job_id),
        ("job_spec_sha256", result.job_spec_sha256, job.spec.spec_sha256),
        ("dataset_snapshot_sha256", result.dataset_snapshot_sha256, job.spec.dataset_snapshot_sha256),
        ("methodology_sha256", result.methodology_sha256, job.spec.methodology_sha256),
        ("parameters_sha256", result.parameters_sha256, job.spec.parameters_sha256),
        ("result_sha256", result.result_sha256, job.result_sha256),
    )
    for field, actual, expected in bindings:
        if actual != expected:
            block("provenance_mismatch", field, "Result does not match the completed execution job.")

    if not result.uncertainty_disclosure.strip():
        block("missing_uncertainty", "uncertainty_disclosure",
              "A result must disclose uncertainty and interpretation limits.")

    if result.claim_scope == ClaimScope.CLINICAL_DECISION:
        block("clinical_decision_claim", "claim_scope",
              "This research workspace does not authorize patient-specific or clinical decision claims.")

    if not result.evidence:
        block("missing_evidence", "evidence", "At least one evidence reference is required.")
    evidence_ids: set[str] = set()
    public_licenses: list[str] = []
    for index, item in enumerate(result.evidence):
        _validate_evidence(item)
        if item.evidence_id in evidence_ids:
            block("duplicate_evidence", f"evidence[{index}]", "Evidence identifiers must be unique.")
        evidence_ids.add(item.evidence_id)
        public_licenses.append(item.license_status)
        if item.synthetic:
            block("synthetic_evidence", f"evidence[{index}]",
                  "Synthetic evidence must not be represented as observed surveillance.")
        if item.surveillance_series:
            if item.window_weeks != 26:
                block("invalid_surveillance_window", f"evidence[{index}]",
                      "Surveillance eligibility is evaluated over the trailing 26-week window.")
            if item.observed_weeks < 8 or item.coverage_fraction < 0.70:
                block("insufficient_coverage", f"evidence[{index}]",
                      "Surveillance eligibility requires at least 8 observed weeks and 70% coverage.")
            if item.imputed_weeks:
                block("imputed_observations", f"evidence[{index}]",
                      "Imputed weeks cannot count toward surveillance eligibility.")
        if item.evidence_kind in {"estimated", "modelled"} and not result.uncertainty_disclosure.strip():
            block("missing_uncertainty", "uncertainty_disclosure",
                  "Estimated or modelled evidence requires uncertainty disclosure.")

    if audience == "public" and any(status != "verified" for status in public_licenses):
        block("license_not_cleared", "evidence",
              "Public output is blocked until every source license is human-verified.")

    _digest(result.output_manifest_sha256, "output_manifest_sha256")
    if not result.outputs:
        block("missing_outputs", "outputs", "At least one output descriptor is required.")
    output_ids: set[str] = set()
    total_bytes = 0
    for index, item in enumerate(result.outputs):
        _validate_output(item, max_output_bytes=job.spec.resource_limits.max_output_bytes)
        if item.output_id in output_ids:
            block("duplicate_output", f"outputs[{index}]", "Output identifiers must be unique.")
        output_ids.add(item.output_id)
        total_bytes += item.size_bytes
    if total_bytes > job.spec.resource_limits.max_output_bytes:
        block("output_budget_exceeded", "outputs", "Combined output size exceeds the job budget.")
    if result.output_manifest_sha256 != output_manifest_digest(result.outputs):
        block("output_manifest_mismatch", "output_manifest_sha256",
              "Output descriptors do not match the declared manifest digest.")

    return ResultGateReport(
        GateStatus.BLOCKED if issues else GateStatus.ACCEPTED,
        result.result_id, result.result_sha256, tuple(issues),
        len(result.evidence), len(result.outputs), total_bytes,
    )
