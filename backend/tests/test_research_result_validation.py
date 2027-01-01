from dataclasses import replace
import pytest

from app.research_execution import (
    ResourceLimits, create_job, claim_job, start_job, complete_job,
)
from app.research_result_validation import (
    ClaimScope, GateStatus, OutputFile, ResearchResult, ResultEvidence,
    output_manifest_digest, validate_research_result,
)

H1, H2, H3, H4 = ("a" * 64, "b" * 64, "c" * 64, "d" * 64)
NOW = "2027-01-01T10:00:00Z"


def completed_job():
    job = create_job(
        job_id="job-1", organization_id="org-1", artifact_id="artifact-1",
        artifact_version=1, dataset_snapshot_sha256=H1, methodology_sha256=H2,
        code_revision="abc123", parameters_sha256=H3,
        resource_limits=ResourceLimits(600, 1024 * 1024, 10000, 1200),
        created_at=NOW, idempotency_key="idem-1",
    )
    claimed = claim_job(job, worker_id="worker-1", now="2027-01-01T10:01:00Z")
    running = start_job(claimed, worker_id="worker-1", fencing_token=1,
                        now="2027-01-01T10:01:01Z")
    return complete_job(running, worker_id="worker-1", fencing_token=1,
                        now="2027-01-01T10:02:00Z", result_sha256=H4)


def evidence(**overrides):
    values = dict(
        evidence_id="evidence-1", source_code="provider-1", dataset_version="v2027-01",
        evidence_kind="reported", license_status="verified", observed_weeks=20,
        coverage_fraction=0.80, window_weeks=26, surveillance_series=True, synthetic=False, imputed_weeks=0,
        description="Reported weekly surveillance observations.",
    )
    values.update(overrides)
    return ResultEvidence(**values)


def output(**overrides):
    values = dict(
        output_id="output-1", filename="summary.csv", format="csv",
        media_type="text/csv", sha256=H1, size_bytes=100,
    )
    values.update(overrides)
    return OutputFile(**values)


def result(job, **overrides):
    values = dict(
        result_id="result-1", organization_id=job.spec.organization_id,
        job_id=job.spec.job_id, job_spec_sha256=job.spec.spec_sha256,
        dataset_snapshot_sha256=job.spec.dataset_snapshot_sha256,
        methodology_sha256=job.spec.methodology_sha256,
        parameters_sha256=job.spec.parameters_sha256, result_sha256=job.result_sha256,
        output_manifest_sha256=output_manifest_digest((output(),)),
        generated_at="2027-01-01T10:03:00Z", claim_scope=ClaimScope.DESCRIPTIVE,
        locale="en", summary="Descriptive summary of reported observations.",
        methodology_disclosure="Weekly aggregation and quality checks were applied.",
        limitations="Reporting delays and differences in ascertainment remain.",
        uncertainty_disclosure="Observed values are subject to reporting uncertainty.",
        evidence=(evidence(),), outputs=(output(),),
    )
    values.update(overrides)
    return ResearchResult(**values)


def test_exact_execution_binding_and_valid_result_are_accepted():
    job = completed_job()
    report = validate_research_result(result(job), job)
    assert report.status == GateStatus.ACCEPTED
    assert report.evidence_count == 1 and report.output_count == 1
    assert report.total_output_bytes == 100


@pytest.mark.parametrize("field", [
    "organization_id", "job_id", "job_spec_sha256",
    "dataset_snapshot_sha256", "methodology_sha256",
    "parameters_sha256", "result_sha256",
])
def test_result_cannot_be_rebound_to_other_execution(field):
    job = completed_job()
    original = result(job)
    value = getattr(original, field)
    changed = ("org-other" if field == "organization_id" else
               "job-other" if field == "job_id" else
               (H1 if value != H1 else H2))
    report = validate_research_result(replace(original, **{field: changed}), job)
    assert report.status == GateStatus.BLOCKED
    assert any(issue.code == "provenance_mismatch" for issue in report.issues)


def test_only_successful_execution_can_be_validated():
    queued = create_job(
        job_id="job-2", organization_id="org-1", artifact_id="artifact-1",
        artifact_version=1, dataset_snapshot_sha256=H1, methodology_sha256=H2,
        code_revision="abc123", parameters_sha256=H3,
        resource_limits=ResourceLimits(600, 1024, 1000, 1200),
        created_at=NOW, idempotency_key="idem-2",
    )
    with pytest.raises(ValueError, match="successfully completed"):
        validate_research_result(result(completed_job()), queued)


def test_synthetic_imputed_and_low_coverage_evidence_are_blocked():
    job = completed_job()
    bad_evidence = (
        evidence(evidence_id="synthetic-1", evidence_kind="synthetic", synthetic=True),
        evidence(evidence_id="imputed-1", imputed_weeks=2),
        evidence(evidence_id="low-coverage", observed_weeks=7, coverage_fraction=0.69),
    )
    report = validate_research_result(result(job, evidence=bad_evidence), job)
    codes = {issue.code for issue in report.issues}
    assert {"synthetic_evidence", "imputed_observations", "insufficient_coverage"} <= codes


def test_public_output_requires_human_verified_source_licenses():
    job = completed_job()
    private = result(job, evidence=(evidence(license_status="unverified"),))
    assert validate_research_result(private, job, audience="internal").status == GateStatus.ACCEPTED
    public = validate_research_result(private, job, audience="public")
    assert public.status == GateStatus.BLOCKED
    assert "license_not_cleared" in {issue.code for issue in public.issues}


def test_clinical_decision_claim_is_blocked():
    job = completed_job()
    report = validate_research_result(
        result(job, claim_scope=ClaimScope.CLINICAL_DECISION), job,
    )
    assert report.status == GateStatus.BLOCKED
    assert "clinical_decision_claim" in {issue.code for issue in report.issues}


def test_output_count_size_and_filename_controls():
    job = completed_job()
    duplicate = output(output_id="output-1", filename="other.csv", sha256=H2)
    report = validate_research_result(result(job, outputs=(output(), duplicate)), job)
    assert "duplicate_output" in {issue.code for issue in report.issues}
    with pytest.raises(ValueError, match="basename"):
        validate_research_result(
            result(job, outputs=(output(filename="../escape.csv"),)), job,
        )
    with pytest.raises(ValueError, match="unsupported"):
        validate_research_result(
            result(job, outputs=(output(format="exe"),)), job,
        )
    with pytest.raises(ValueError, match="exceeds"):
        validate_research_result(
            result(job, outputs=(output(size_bytes=10001),)), job,
        )


def test_duplicate_evidence_is_blocked():
    job = completed_job()
    report = validate_research_result(
        result(job, evidence=(evidence(), evidence(source_code="provider-2"))), job,
    )
    assert "duplicate_evidence" in {issue.code for issue in report.issues}


def test_output_manifest_digest_is_order_independent():
    a, b = output(), output(output_id="output-2", filename="plot.png", format="png",
                            media_type="image/png", sha256=H2, size_bytes=200)
    assert output_manifest_digest((a, b)) == output_manifest_digest((b, a))


def test_modelled_evidence_and_uncertainty_disclosure_are_explicit():
    job = completed_job()
    modelled = evidence(evidence_kind="modelled")
    report = validate_research_result(
        result(job, evidence=(modelled,), uncertainty_disclosure=""), job,
    )
    assert report.status == GateStatus.BLOCKED



def test_surveillance_requires_exact_26_week_window_and_observed_coverage():
    job = completed_job()
    wrong_window = evidence(window_weeks=52)
    report = validate_research_result(result(job, evidence=(wrong_window,)), job)
    assert "invalid_surveillance_window" in {issue.code for issue in report.issues}


def test_non_surveillance_evidence_is_not_misclassified_by_surveillance_threshold():
    job = completed_job()
    non_surveillance = evidence(surveillance_series=False, observed_weeks=1,
                                 coverage_fraction=0.1, window_weeks=1)
    report = validate_research_result(result(job, evidence=(non_surveillance,)), job)
    assert report.status == GateStatus.ACCEPTED
