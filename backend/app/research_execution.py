"""Pure research execution control-plane contracts.

No queue, worker, persistence, authentication or execution is performed here.
Callers must enforce authorization and commit state changes atomically.
"""
from __future__ import annotations

from dataclasses import dataclass, replace
from datetime import datetime, timedelta
from enum import Enum
import hashlib
import json
import re

_SHA256 = re.compile(r"^[0-9a-f]{64}$")
_TOKEN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.:-]{0,127}$")


class JobState(str, Enum):
    QUEUED = "queued"
    CLAIMED = "claimed"
    RUNNING = "running"
    RETRY_WAIT = "retry_wait"
    CANCEL_REQUESTED = "cancel_requested"
    SUCCEEDED = "succeeded"
    FAILED = "failed"
    CANCELLED = "cancelled"


class FailureClass(str, Enum):
    RETRYABLE = "retryable"
    PERMANENT = "permanent"


@dataclass(frozen=True, slots=True)
class ResourceLimits:
    max_wall_seconds: int
    max_memory_bytes: int
    max_output_bytes: int
    max_cpu_seconds: int


@dataclass(frozen=True, slots=True)
class JobSpec:
    job_id: str
    organization_id: str
    artifact_id: str
    artifact_version: int
    dataset_snapshot_sha256: str
    methodology_sha256: str
    code_revision: str
    parameters_sha256: str
    resource_limits: ResourceLimits
    created_at: str
    idempotency_key: str
    spec_sha256: str


@dataclass(frozen=True, slots=True)
class ExecutionJob:
    spec: JobSpec
    state: JobState
    attempt: int
    max_attempts: int
    created_at: str
    updated_at: str
    available_at: str
    worker_id: str | None = None
    lease_until: str | None = None
    fencing_token: int = 0
    cancel_reason: str | None = None
    failure_code: str | None = None
    result_sha256: str | None = None


@dataclass(frozen=True, slots=True)
class ResourceUsage:
    job_id: str
    organization_id: str
    attempt: int
    worker_id: str
    fencing_token: int
    wall_seconds: int
    cpu_seconds: int
    peak_memory_bytes: int
    output_bytes: int
    recorded_at: str


def _token(value: str, field: str) -> None:
    if not isinstance(value, str) or not _TOKEN.fullmatch(value):
        raise ValueError(f"invalid {field}")


def _digest(value: str, field: str) -> None:
    if not isinstance(value, str) or not _SHA256.fullmatch(value):
        raise ValueError(f"{field} must be lowercase SHA-256")


def _time(value: str, field: str) -> datetime:
    if not isinstance(value, str) or len(value) > 40:
        raise ValueError(f"invalid {field}")
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as exc:
        raise ValueError(f"{field} must be ISO-8601") from exc
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise ValueError(f"{field} must include timezone")
    return parsed


def _utc(value: datetime) -> str:
    return value.isoformat().replace("+00:00", "Z")


def _hash(payload: dict) -> str:
    encoded = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(encoded.encode("utf-8")).hexdigest()


def _validate_limits(limits: ResourceLimits) -> None:
    if not isinstance(limits, ResourceLimits):
        raise ValueError("resource_limits must be ResourceLimits")
    for field in ("max_wall_seconds", "max_memory_bytes", "max_output_bytes", "max_cpu_seconds"):
        value = getattr(limits, field)
        if not isinstance(value, int) or isinstance(value, bool) or value <= 0:
            raise ValueError(f"{field} must be a positive integer")
    if limits.max_cpu_seconds > limits.max_wall_seconds * 64:
        raise ValueError("cpu limit is implausibly larger than wall limit")


def _spec_payload(*, job_id, organization_id, artifact_id, artifact_version,
                  dataset_snapshot_sha256, methodology_sha256, code_revision,
                  parameters_sha256, resource_limits, created_at, idempotency_key):
    return {
        "job_id": job_id, "organization_id": organization_id, "artifact_id": artifact_id,
        "artifact_version": artifact_version, "dataset_snapshot_sha256": dataset_snapshot_sha256,
        "methodology_sha256": methodology_sha256, "code_revision": code_revision,
        "parameters_sha256": parameters_sha256,
        "resource_limits": {
            "max_wall_seconds": resource_limits.max_wall_seconds,
            "max_memory_bytes": resource_limits.max_memory_bytes,
            "max_output_bytes": resource_limits.max_output_bytes,
            "max_cpu_seconds": resource_limits.max_cpu_seconds,
        },
        "created_at": created_at, "idempotency_key": idempotency_key,
    }


def create_job(*, job_id: str, organization_id: str, artifact_id: str,
               artifact_version: int, dataset_snapshot_sha256: str,
               methodology_sha256: str, code_revision: str, parameters_sha256: str,
               resource_limits: ResourceLimits, created_at: str,
               idempotency_key: str, max_attempts: int = 3) -> ExecutionJob:
    """Create a validated immutable execution request; does not enqueue or run it."""
    for value, field in ((job_id, "job_id"), (organization_id, "organization_id"),
                         (artifact_id, "artifact_id"), (code_revision, "code_revision"),
                         (idempotency_key, "idempotency_key")):
        _token(value, field)
    for value, field in ((dataset_snapshot_sha256, "dataset_snapshot_sha256"),
                         (methodology_sha256, "methodology_sha256"),
                         (parameters_sha256, "parameters_sha256")):
        _digest(value, field)
    if not isinstance(artifact_version, int) or isinstance(artifact_version, bool) or artifact_version < 1:
        raise ValueError("artifact_version must be positive")
    if not isinstance(max_attempts, int) or isinstance(max_attempts, bool) or not 1 <= max_attempts <= 8:
        raise ValueError("max_attempts must be between 1 and 8")
    _validate_limits(resource_limits)
    created = _utc(_time(created_at, "created_at"))
    payload = _spec_payload(
        job_id=job_id, organization_id=organization_id, artifact_id=artifact_id,
        artifact_version=artifact_version, dataset_snapshot_sha256=dataset_snapshot_sha256,
        methodology_sha256=methodology_sha256, code_revision=code_revision,
        parameters_sha256=parameters_sha256, resource_limits=resource_limits,
        created_at=created, idempotency_key=idempotency_key,
    )
    spec = JobSpec(job_id, organization_id, artifact_id, artifact_version,\n                   dataset_snapshot_sha256, methodology_sha256, code_revision,\n                   parameters_sha256, resource_limits, created, idempotency_key, _hash(payload))
    return ExecutionJob(spec, JobState.QUEUED, 0, max_attempts, created, created, created)


def validate_job_spec(spec: JobSpec) -> bool:
    if not isinstance(spec, JobSpec):
        return False
    try:
        payload = _spec_payload(
            job_id=spec.job_id, organization_id=spec.organization_id, artifact_id=spec.artifact_id,
            artifact_version=spec.artifact_version, dataset_snapshot_sha256=spec.dataset_snapshot_sha256,
            methodology_sha256=spec.methodology_sha256, code_revision=spec.code_revision,
            parameters_sha256=spec.parameters_sha256, resource_limits=spec.resource_limits,
            created_at=spec.created_at, idempotency_key=spec.idempotency_key,
        )
        _validate_limits(spec.resource_limits)
        for field in ("job_id", "organization_id", "artifact_id", "code_revision", "idempotency_key"):
            _token(payload[field], field)
        for field in ("dataset_snapshot_sha256", "methodology_sha256", "parameters_sha256"):
            _digest(payload[field], field)
        _time(spec.created_at, "created_at")
        return _hash(payload) == spec.spec_sha256
    except (AttributeError, TypeError, ValueError):
        return False


def resolve_idempotency(existing: dict[tuple[str, str], ExecutionJob], *,
                        organization_id: str, idempotency_key: str,
                        proposed_spec_sha256: str) -> ExecutionJob | None:
    """Return prior job for same tenant/key; reject key reuse with different payload."""
    _token(organization_id, "organization_id")
    _token(idempotency_key, "idempotency_key")
    _digest(proposed_spec_sha256, "proposed_spec_sha256")
    prior = existing.get((organization_id, idempotency_key))
    if prior is None:
        return None
    if prior.spec.organization_id != organization_id:
        raise ValueError("idempotency tenant boundary violation")
    if prior.spec.spec_sha256 != proposed_spec_sha256:
        raise ValueError("idempotency key reused with a different job specification")
    return prior


def _assert_job(job: ExecutionJob) -> None:
    if not isinstance(job, ExecutionJob) or not validate_job_spec(job.spec):
        raise ValueError("invalid job or immutable specification")
    if not isinstance(job.state, JobState):
        raise ValueError("invalid job state")
    if not 0 <= job.attempt <= job.max_attempts <= 8:
        raise ValueError("invalid attempt counters")
    if not isinstance(job.fencing_token, int) or isinstance(job.fencing_token, bool) or job.fencing_token < 0:
        raise ValueError("invalid fencing token")


def claim_job(job: ExecutionJob, *, worker_id: str, now: str,
              lease_seconds: int = 120) -> ExecutionJob:
    """Claim queued/due work or take over an expired lease, advancing its fence."""
    _assert_job(job)
    _token(worker_id, "worker_id")
    current = _time(now, "now")
    if not isinstance(lease_seconds, int) or isinstance(lease_seconds, bool) or not 10 <= lease_seconds <= 3600:
        raise ValueError("lease_seconds must be between 10 and 3600")
    eligible = job.state == JobState.QUEUED or (
        job.state == JobState.RETRY_WAIT and current >= _time(job.available_at, "available_at")
    )
    expired = job.state in {JobState.CLAIMED, JobState.RUNNING} and job.lease_until is not None and current >= _time(job.lease_until, "lease_until")
    if not (eligible or expired):
        raise ValueError("job is not claimable")
    if job.attempt >= job.max_attempts:
        raise ValueError("attempt limit exhausted")
    return replace(job, state=JobState.CLAIMED, attempt=job.attempt + 1,
                   worker_id=worker_id, lease_until=_utc(current + timedelta(seconds=lease_seconds)),
                   fencing_token=job.fencing_token + 1, updated_at=_utc(current),
                   failure_code=None)


def _check_lease(job: ExecutionJob, *, worker_id: str, fencing_token: int, now: str) -> datetime:
    _assert_job(job)
    _token(worker_id, "worker_id")
    if not isinstance(fencing_token, int) or isinstance(fencing_token, bool):
        raise ValueError("invalid fencing token")
    if job.worker_id != worker_id or job.fencing_token != fencing_token:
        raise ValueError("stale worker lease or fencing token")
    if job.lease_until is None:
        raise ValueError("job has no active lease")
    current = _time(now, "now")
    if current >= _time(job.lease_until, "lease_until"):
        raise ValueError("worker lease has expired")
    return current


def start_job(job: ExecutionJob, *, worker_id: str, fencing_token: int, now: str) -> ExecutionJob:
    current = _check_lease(job, worker_id=worker_id, fencing_token=fencing_token, now=now)
    if job.state != JobState.CLAIMED:
        raise ValueError("only a claimed job can start")
    return replace(job, state=JobState.RUNNING, updated_at=_utc(current))


def heartbeat_job(job: ExecutionJob, *, worker_id: str, fencing_token: int,
                  now: str, lease_seconds: int = 120) -> ExecutionJob:
    current = _check_lease(job, worker_id=worker_id, fencing_token=fencing_token, now=now)
    if job.state not in {JobState.CLAIMED, JobState.RUNNING}:
        raise ValueError("job cannot renew a lease in this state")
    if not isinstance(lease_seconds, int) or isinstance(lease_seconds, bool) or not 10 <= lease_seconds <= 3600:
        raise ValueError("lease_seconds must be between 10 and 3600")
    return replace(job, lease_until=_utc(current + timedelta(seconds=lease_seconds)), updated_at=_utc(current))


def complete_job(job: ExecutionJob, *, worker_id: str, fencing_token: int,
                 now: str, result_sha256: str) -> ExecutionJob:
    current = _check_lease(job, worker_id=worker_id, fencing_token=fencing_token, now=now)
    if job.state != JobState.RUNNING:
        raise ValueError("only a running job can complete")
    _digest(result_sha256, "result_sha256")
    return replace(job, state=JobState.SUCCEEDED, result_sha256=result_sha256,
                   updated_at=_utc(current), worker_id=None, lease_until=None)


def fail_job(job: ExecutionJob, *, worker_id: str, fencing_token: int,
             now: str, failure_code: str, failure_class: FailureClass,
             base_backoff_seconds: int = 30, max_backoff_seconds: int = 1800) -> ExecutionJob:
    current = _check_lease(job, worker_id=worker_id, fencing_token=fencing_token, now=now)
    if job.state != JobState.RUNNING:
        raise ValueError("only a running job can fail")
    _token(failure_code, "failure_code")
    if not isinstance(failure_class, FailureClass):
        raise ValueError("invalid failure class")
    if (not isinstance(base_backoff_seconds, int) or isinstance(base_backoff_seconds, bool)
            or not 1 <= base_backoff_seconds <= 3600):
        raise ValueError("invalid base backoff")
    if (not isinstance(max_backoff_seconds, int) or isinstance(max_backoff_seconds, bool)
            or not base_backoff_seconds <= max_backoff_seconds <= 86400):
        raise ValueError("invalid maximum backoff")
    retry = failure_class == FailureClass.RETRYABLE and job.attempt < job.max_attempts
    delay = min(base_backoff_seconds * (2 ** max(job.attempt - 1, 0)), max_backoff_seconds)
    return replace(job, state=JobState.RETRY_WAIT if retry else JobState.FAILED,
                   available_at=_utc(current + timedelta(seconds=delay)) if retry else job.available_at,
                   failure_code=failure_code, updated_at=_utc(current),
                   worker_id=None, lease_until=None)


def request_cancel(job: ExecutionJob, *, organization_id: str, reason: str, now: str) -> ExecutionJob:
    _assert_job(job)
    _token(organization_id, "organization_id")
    if organization_id != job.spec.organization_id:
        raise ValueError("job organization mismatch")
    _token(reason, "reason")
    current = _utc(_time(now, "now"))
    if job.state in {JobState.SUCCEEDED, JobState.FAILED, JobState.CANCELLED}:
        raise ValueError("terminal job cannot be cancelled")
    if job.state == JobState.QUEUED or job.state == JobState.RETRY_WAIT:
        return replace(job, state=JobState.CANCELLED, cancel_reason=reason,
                       updated_at=current, worker_id=None, lease_until=None)
    return replace(job, state=JobState.CANCEL_REQUESTED, cancel_reason=reason, updated_at=current)


def acknowledge_cancel(job: ExecutionJob, *, worker_id: str, fencing_token: int, now: str) -> ExecutionJob:
    current = _check_lease(job, worker_id=worker_id, fencing_token=fencing_token, now=now)
    if job.state != JobState.CANCEL_REQUESTED:
        raise ValueError("cancellation was not requested")
    return replace(job, state=JobState.CANCELLED, updated_at=_utc(current),
                   worker_id=None, lease_until=None)


def record_resource_usage(job: ExecutionJob, *, worker_id: str, fencing_token: int,
                          wall_seconds: int, cpu_seconds: int, peak_memory_bytes: int,
                          output_bytes: int, recorded_at: str) -> ResourceUsage:
    _assert_job(job)
    _token(worker_id, "worker_id")
    if job.worker_id != worker_id or job.fencing_token != fencing_token:
        raise ValueError("stale worker cannot record resource usage")
    values = (wall_seconds, cpu_seconds, peak_memory_bytes, output_bytes)
    if any(not isinstance(v, int) or isinstance(v, bool) or v < 0 for v in values):
        raise ValueError("resource usage values must be non-negative integers")
    limits = job.spec.resource_limits
    if wall_seconds > limits.max_wall_seconds or cpu_seconds > limits.max_cpu_seconds:
        raise ValueError("execution exceeded time resource limits")
    if peak_memory_bytes > limits.max_memory_bytes or output_bytes > limits.max_output_bytes:
        raise ValueError("execution exceeded memory or output resource limits")
    _time(recorded_at, "recorded_at")
    return ResourceUsage(job.spec.job_id, job.spec.organization_id, job.attempt,
                         worker_id, fencing_token, wall_seconds, cpu_seconds,
                         peak_memory_bytes, output_bytes, _utc(_time(recorded_at, "recorded_at")))
