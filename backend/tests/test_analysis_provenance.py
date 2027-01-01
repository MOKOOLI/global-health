from dataclasses import replace
import pytest

from app.analysis_provenance import (
    compare_dataset_snapshots, create_analysis_provenance,
    create_dataset_snapshot, validate_dataset_snapshot,
)

H1 = "a" * 64
H2 = "b" * 64
H3 = "c" * 64
H4 = "d" * 64


def _snapshot(**overrides):
    values = dict(
        snapshot_id="snap-1", organization_id="org-1",
        created_at="2027-01-01T10:00:00Z", schema_version="v2",
        source_versions={"WHO_GHO": "2026-Q4", "OWID": "2026-12"},
        license_statuses={"WHO_GHO": "unverified", "OWID": "verified"},
        filters_sha256=H1, record_fingerprints=(H2, H3),
        synthetic_records_excluded=7,
    )
    values.update(overrides)
    return create_dataset_snapshot(**values)


def test_snapshot_manifest_is_order_independent_and_records_exclusions():
    one = _snapshot(record_fingerprints=(H2, H3))
    two = _snapshot(record_fingerprints=(H3, H2),
                    source_versions={"OWID": "2026-12", "WHO_GHO": "2026-Q4"},
                    license_statuses={"OWID": "verified", "WHO_GHO": "unverified"})
    assert one == two
    assert one.record_count == 2
    assert one.synthetic_records_excluded == 7
    validate_dataset_snapshot(one)


def test_snapshot_changes_when_records_or_filters_change():
    one = _snapshot()
    changed = _snapshot(record_fingerprints=(H2, H4))
    filtered = _snapshot(filters_sha256=H4)
    assert one.manifest_sha256 != changed.manifest_sha256
    assert one.manifest_sha256 != filtered.manifest_sha256
    diff = compare_dataset_snapshots(one, changed)
    assert diff.records_changed is True
    assert diff.record_count_delta == 0
    assert diff.filters_changed is False


def test_snapshot_rejects_bad_hashes_duplicate_records_and_license_gaps():
    with pytest.raises(ValueError, match="SHA-256"):
        _snapshot(filters_sha256="bad")
    with pytest.raises(ValueError, match="duplicate"):
        _snapshot(record_fingerprints=(H2, H2))
    with pytest.raises(ValueError, match="exactly one"):
        _snapshot(license_statuses={"WHO_GHO": "verified"})
    with pytest.raises(ValueError, match="license"):
        _snapshot(license_statuses={"WHO_GHO": "approved", "OWID": "verified"})


def test_snapshot_validator_detects_tampered_manifest_and_structural_metadata():
    snapshot = _snapshot()
    with pytest.raises(ValueError, match="manifest mismatch"):
        validate_dataset_snapshot(replace(snapshot, records_sha256=H4))
    with pytest.raises(ValueError, match="manifest mismatch"):
        validate_dataset_snapshot(replace(snapshot, record_count=3))
    with pytest.raises(ValueError, match="record_count"):
        validate_dataset_snapshot(replace(snapshot, record_count=-1))
    with pytest.raises(ValueError, match="manifest mismatch"):
        validate_dataset_snapshot(replace(snapshot, organization_id="org-other"))


def test_analysis_provenance_binds_exact_snapshot_method_code_parameters_and_output():
    snapshot = _snapshot()
    provenance = create_analysis_provenance(
        analysis_id="analysis-1", organization_id="org-1", snapshot=snapshot,
        methodology_sha256=H1, code_revision="git:abc123",
        parameters_sha256=H2, output_sha256=H3,
        executed_at="2027-01-02T10:00:00Z",
        runtime_versions={"python": "3.12", "numpy": "2.1"},
        random_seed=42, warnings=("Small sample in two regions.",),
    )
    assert provenance.snapshot_sha256 == snapshot.manifest_sha256
    assert provenance.runtime_versions == (("numpy", "2.1"), ("python", "3.12"))
    assert provenance.random_seed == 42


def test_analysis_provenance_rejects_cross_tenant_or_incomplete_run_metadata():
    snapshot = _snapshot()
    args = dict(
        analysis_id="analysis-1", snapshot=snapshot, methodology_sha256=H1,
        code_revision="git:abc123", parameters_sha256=H2, output_sha256=H3,
        executed_at="2027-01-02T10:00:00Z", runtime_versions={"python": "3.12"},
    )
    with pytest.raises(ValueError, match="organization"):
        create_analysis_provenance(organization_id="org-other", **args)
    with pytest.raises(ValueError, match="runtime"):
        create_analysis_provenance(organization_id="org-1",
                                   **{**args, "runtime_versions": {}})
    with pytest.raises(ValueError, match="timezone"):
        create_analysis_provenance(organization_id="org-1",
                                   **{**args, "executed_at": "2027-01-02T10:00:00"})


def test_snapshot_diff_reports_sources_versions_and_license_changes():
    one = _snapshot()
    two = _snapshot(
        snapshot_id="snap-2",
        source_versions={"WHO_GHO": "2027-Q1", "CDC": "2027-01"},
        license_statuses={"WHO_GHO": "verified", "CDC": "unknown"},
        record_fingerprints=(H2,),
    )
    diff = compare_dataset_snapshots(one, two)
    assert diff.added_sources == ("CDC",)
    assert diff.removed_sources == ("OWID",)
    assert diff.changed_source_versions == ("WHO_GHO",)
    assert diff.license_status_changes == ("WHO_GHO",)
    assert diff.record_count_delta == -1
    with pytest.raises(ValueError, match="organizations"):
        compare_dataset_snapshots(one, _snapshot(organization_id="org-2"))
