from dataclasses import replace
import pytest

from app.research_execution import *


H1 = "a" * 64
H2 = "b" * 64
H3 = "c" * 64
LIMITS = ResourceLimits(600, 512 * 1024 * 1024, 20 * 1024 * 1024, 1200)


def job(**overrides):
    values = dict(
        job_id="job-1", organization_id="org-1", artifact_id="artifact-1",
        artifact_version=2, dataset_snapshot_sha256=H1, methodology_sha256=H2,
        code_revision="abc123", parameters_sha256=H3, resource_limits=LIMITS,
        created_at="2027-01-01T10:00:00Z", idempotency_key="idem-1", max_attempts=3,
    )
    values.update(overrides)
    return create_job(**values)


def claimed_running():
    claimed = claim_job(job(), worker_id="worker-1", now="2027-01-01T10:01:00Z")
    running = start_job(claimed, worker_id="worker-1", fencing_token=claimed.fencing_token,
                        now="2027-01-01T10:01:01Z")
    return running


def test_job_spec_is_immutable_and_content_addressed():
    item = job()
    assert validate_job_spec(item.spec)
    assert item.spec.spec_sha256 == job().spec.spec_sha256
    assert not validate_job_spec(replace(item.spec, artifact_version=9))
    with pytest.raises(ValueError, match="positive"):
        job(artifact_version=0)


@pytest.mark.parametrize("limits", [
    ResourceLimits(0, 100, 100, 10),
    ResourceLimits(10, -1, 100, 10),
    ResourceLimits(10, 100, 100, 10000),
    ResourceLimits(True, 100, 100, 10),
])
def test_resource_limits_fail_closed(limits):
    with pytest.raises(ValueError):
        job(resource_limits=limits)


def test_idempotency_is_tenant_scoped_and_rejects_payload_conflict():
    first = job()
    index = {("org-1", "idem-1"): first}
    assert resolve_idempotency(index, organization_id="org-1",
                               idempotency_key="idem-1",
                               proposed_spec_sha256=first.spec.spec_sha256) is first
    with pytest.raises(ValueError, match="different"):
        resolve_idempotency(index, organization_id="org-1",
                             idempotency_key="idem-1", proposed_spec_sha256=H2)
    assert resolve_idempotency(index, organization_id="org-2",
                               idempotency_key="idem-1",
                               proposed_spec_sha256=first.spec.spec_sha256) is None


def test_claim_start_heartbeat_and_fenced_completion():
    queued = job()
    claimed = claim_job(queued, worker_id="worker-1", now="2027-01-01T10:01:00Z")
    assert claimed.attempt == 1 and claimed.fencing_token == 1
    running = start_job(claimed, worker_id="worker-1", fencing_token=1,
                        now="2027-01-01T10:01:01Z")
    renewed = heartbeat_job(running, worker_id="worker-1", fencing_token=1,
                            now="2027-01-01T10:01:30Z", lease_seconds=300)
    done = complete_job(renewed, worker_id="worker-1", fencing_token=1,
                        now="2027-01-01T10:02:00Z", result_sha256=H3)
    assert done.state == JobState.SUCCEEDED and done.result_sha256 == H3
    with pytest.raises(ValueError, match="terminal|claimable"):
        claim_job(done, worker_id="worker-2", now="2027-01-01T10:03:00Z")


def test_expired_lease_takeover_fences_stale_worker():
    first = claim_job(job(), worker_id="worker-1", now="2027-01-01T10:01:00Z", lease_seconds=30)
    takeover = claim_job(first, worker_id="worker-2", now="2027-01-01T10:01:30Z")
    assert takeover.fencing_token == first.fencing_token + 1
    with pytest.raises(ValueError, match="stale"):
        start_job(takeover, worker_id="worker-1", fencing_token=first.fencing_token,
                  now="2027-01-01T10:01:31Z")
    running = start_job(takeover, worker_id="worker-2", fencing_token=takeover.fencing_token,
                        now="2027-01-01T10:01:31Z")
    with pytest.raises(ValueError, match="stale"):
        complete_job(running, worker_id="worker-1", fencing_token=first.fencing_token,
                     now="2027-01-01T10:01:32Z", result_sha256=H2)


def test_retry_policy_is_bounded_and_permanent_failure_is_terminal():
    running = claimed_running()
    retry = fail_job(running, worker_id="worker-1", fencing_token=1,
                     now="2027-01-01T10:02:00Z", failure_code="temporary_unavailable",
                     failure_class=FailureClass.RETRYABLE, base_backoff_seconds=30)
    assert retry.state == JobState.RETRY_WAIT
    assert retry.available_at == "2027-01-01T10:02:30Z"
    with pytest.raises(ValueError, match="claimable"):
        claim_job(retry, worker_id="worker-2", now="2027-01-01T10:02:29Z")
    second = claim_job(retry, worker_id="worker-2", now="2027-01-01T10:02:30Z")
    second = start_job(second, worker_id="worker-2", fencing_token=2,
                       now="2027-01-01T10:02:31Z")
    failed = fail_job(second, worker_id="worker-2", fencing_token=2,
                      now="2027-01-01T10:03:00Z", failure_code="invalid_input",
                      failure_class=FailureClass.PERMANENT)
    assert failed.state == JobState.FAILED


def test_retry_attempt_limit_and_backoff_validation():
    running = claimed_running()
    with pytest.raises(ValueError, match="maximum backoff"):
        fail_job(running, worker_id="worker-1", fencing_token=1,
                 now="2027-01-01T10:02:00Z", failure_code="temporary",
                 failure_class=FailureClass.RETRYABLE, base_backoff_seconds=60,
                 max_backoff_seconds=30)


def test_cancel_queued_and_running_jobs_without_stale_resurrection():
    cancelled = request_cancel(job(), organization_id="org-1", reason="user_requested",
                               now="2027-01-01T10:01:00Z")
    assert cancelled.state == JobState.CANCELLED
    running = claimed_running()
    requested = request_cancel(running, organization_id="org-1", reason="owner_request",
                               now="2027-01-01T10:02:00Z")
    assert requested.state == JobState.CANCEL_REQUESTED
    acknowledged = acknowledge_cancel(requested, worker_id="worker-1", fencing_token=1,
                                      now="2027-01-01T10:02:01Z")
    assert acknowledged.state == JobState.CANCELLED
    with pytest.raises(ValueError, match="organization"):
        request_cancel(running, organization_id="org-other", reason="cancel",
                       now="2027-01-01T10:02:00Z")


def test_usage_is_privacy_minimized_and_enforced_against_limits():
    running = claimed_running()
    usage = record_resource_usage(
        running, worker_id="worker-1", fencing_token=1, wall_seconds=100,
        cpu_seconds=80, peak_memory_bytes=1024, output_bytes=2048,
        recorded_at="2027-01-01T10:03:00Z",
    )
    assert usage.organization_id == "org-1" and usage.output_bytes == 2048
    assert not hasattr(usage, "payload") and not hasattr(usage, "user_email")
    with pytest.raises(ValueError, match="exceeded"):
        record_resource_usage(
            running, worker_id="worker-1", fencing_token=1, wall_seconds=700,
            cpu_seconds=80, peak_memory_bytes=1024, output_bytes=2048,
            recorded_at="2027-01-01T10:03:00Z",
        )


def test_lease_expiry_and_invalid_worker_inputs_are_rejected():
    claimed = claim_job(job(), worker_id="worker-1", now="2027-01-01T10:01:00Z", lease_seconds=10)
    with pytest.raises(ValueError, match="expired"):
        start_job(claimed, worker_id="worker-1", fencing_token=1,
                  now="2027-01-01T10:01:10Z")
    with pytest.raises(ValueError, match="lease_seconds"):
        claim_job(job(), worker_id="worker-2", now="2027-01-01T10:01:00Z", lease_seconds=2)
