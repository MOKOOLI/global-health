from dataclasses import replace

import pytest

from app.source_quality import (
    LicenseStatus, OperationalStatus, SourceQualityInput, assess_source_quality,
)

NOW = "2027-01-01T12:00:00Z"


def source(**overrides):
    values = dict(
        source_id="provider-a", source_kind="surveillance", evaluated_at=NOW,
        last_observed_at="2026-12-30T12:00:00Z", observed_weeks=20,
        window_weeks=26, longest_gap_weeks=1, imputed_weeks=0,
        synthetic=False, provider_identity_present=True, dataset_version_present=True,
        methodology_present=True, retrieval_timestamp_present=True, terms_url_present=True,
        license_status=LicenseStatus.VERIFIED,
    )
    values.update(overrides)
    return SourceQualityInput(**values)


def test_complete_recent_surveillance_source_is_operationally_ready():
    report = assess_source_quality(source())
    assert report.status == OperationalStatus.READY
    assert report.provenance.score == 100
    assert report.freshness.score == 100
    assert report.temporal_coverage.score == 100
    assert report.continuity.score == 88
    assert report.public_license_cleared is True


@pytest.mark.parametrize("overrides,reason", [
    ({"synthetic": True}, "synthetic_source"),
    ({"observed_weeks": 7}, "surveillance_coverage_below_threshold"),
    ({"observed_weeks": 18, "imputed_weeks": 1}, "imputed_weeks_present"),
    ({"window_weeks": 52}, "surveillance_window_not_26_weeks"),
])
def test_hard_surveillance_gates_exclude_source(overrides, reason):
    report = assess_source_quality(source(**overrides))
    assert report.status == OperationalStatus.EXCLUDED
    assert reason in report.reasons


def test_exact_70_percent_coverage_and_eight_weeks_is_eligible():
    report = assess_source_quality(source(observed_weeks=19))
    assert report.status == OperationalStatus.READY
    assert report.temporal_coverage.score == 100


def test_provenance_missing_requires_review_and_explains_each_dimension():
    report = assess_source_quality(source(methodology_present=False))
    assert report.status == OperationalStatus.REVIEW
    assert report.provenance.score == 80
    assert "provenance_incomplete" in report.reasons


@pytest.mark.parametrize("days,score", [
    (7, 100), (8, 80), (14, 80), (15, 60), (21, 60),
    (22, 30), (35, 30), (36, 0),
])
def test_freshness_bands_are_explicit(days, score):
    from datetime import datetime, timedelta, timezone
    observed = datetime(2027, 1, 1, 12, tzinfo=timezone.utc) - timedelta(days=days)
    report = assess_source_quality(source(last_observed_at=observed.isoformat()))
    assert report.freshness.score == score


def test_long_gap_is_review_not_silently_smoothed():
    report = assess_source_quality(source(longest_gap_weeks=5))
    assert report.status == OperationalStatus.REVIEW
    assert "long_observation_gap" in report.reasons
    assert report.continuity.score == 38


def test_non_surveillance_sources_do_not_inherit_surveillance_thresholds():
    report = assess_source_quality(source(
        source_kind="non_surveillance", observed_weeks=1, window_weeks=1,
        longest_gap_weeks=0,
    ))
    assert report.status == OperationalStatus.READY
    assert report.temporal_coverage.score is None
    assert report.temporal_coverage.label == "not_applicable"


def test_license_is_independent_from_operational_dimensions():
    verified = assess_source_quality(source(license_status=LicenseStatus.VERIFIED))
    unknown = assess_source_quality(source(license_status=LicenseStatus.UNKNOWN))
    assert verified.status == unknown.status == OperationalStatus.READY
    assert verified.provenance == unknown.provenance
    assert verified.freshness == unknown.freshness
    assert verified.temporal_coverage == unknown.temporal_coverage
    assert verified.continuity == unknown.continuity
    assert verified.public_license_cleared is True
    assert unknown.public_license_cleared is False


def test_assessment_digest_is_deterministic_and_changes_with_inputs():
    first = assess_source_quality(source())
    again = assess_source_quality(source())
    changed = assess_source_quality(source(longest_gap_weeks=2))
    assert first.assessment_sha256 == again.assessment_sha256
    assert first.assessment_sha256 != changed.assessment_sha256


@pytest.mark.parametrize("field,value", [
    ("observed_weeks", True), ("window_weeks", 0),
    ("longest_gap_weeks", -1), ("imputed_weeks", 27),
    ("synthetic", "false"), ("provider_identity_present", 1),
])
def test_invalid_source_metadata_is_rejected(field, value):
    with pytest.raises(ValueError):
        assess_source_quality(source(**{field: value}))


def test_timezone_is_required_and_future_observations_are_rejected():
    with pytest.raises(ValueError, match="timezone"):
        assess_source_quality(source(evaluated_at="2027-01-01T12:00:00"))
    with pytest.raises(ValueError, match="future"):
        assess_source_quality(source(last_observed_at="2027-01-02T00:00:00Z"))
