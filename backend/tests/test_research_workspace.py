from dataclasses import replace
import pytest

from app.research_workspace import (
    ArtifactStatus, EvidenceKind, EvidenceReference, ResearchArtifact, SourceReference,
    evidence_summary, reproducibility_manifest, validate_artifact,
)


def _artifact():
    src = SourceReference("WHO_GHO", "2026-Q4", "2026-12-31T12:00:00Z",
                          "https://www.who.int/data/gho", "unverified")
    evidence = EvidenceReference("ev-1", EvidenceKind.REPORTED, src,
                                "Coverage is incomplete in several countries.",
                                "Not a clinical decision rule.")
    return ResearchArtifact(
        "artifact-1", "org-a", "Global influenza review", "en", ArtifactStatus.DRAFT,
        "2027-01-01T10:00:00Z", "2027-01-01T10:00:00Z",
        "Descriptive analysis; no causal inference.", (evidence,)
    )


def test_reproducibility_manifest_is_deterministic_and_labels_evidence():
    artifact = _artifact()
    first = reproducibility_manifest(artifact)
    second = reproducibility_manifest(artifact)
    assert first == second
    assert first["evidence_summary"]["reported"] == 1
    assert first["evidence"][0]["limitations"] == "Not a clinical decision rule."
    assert len(first["manifest_sha256"]) == 64


def test_artifact_requires_evidence_and_valid_source_provenance():
    artifact = _artifact()
    with pytest.raises(ValueError):
        validate_artifact(replace(artifact, evidence=()))
    bad_source = replace(artifact.evidence[0].source, url="http://insecure.example")
    bad_evidence = replace(artifact.evidence[0], source=bad_source)
    with pytest.raises(ValueError):
        validate_artifact(replace(artifact, evidence=(bad_evidence,)))


def test_artifact_rejects_duplicate_evidence_and_invalid_snapshot_hash():
    artifact = _artifact()
    duplicate = replace(artifact, evidence=(artifact.evidence[0], artifact.evidence[0]))
    with pytest.raises(ValueError):
        validate_artifact(duplicate)
    with pytest.raises(ValueError):
        validate_artifact(replace(artifact, snapshot_sha256="not-a-hash"))


def test_source_rejects_embedded_credentials_and_unreviewed_license_claims():
    artifact = _artifact()
    source = replace(artifact.evidence[0].source,
                     url="https://user:password@provider.example/data")
    evidence = replace(artifact.evidence[0], source=source)
    with pytest.raises(ValueError):
        validate_artifact(replace(artifact, evidence=(evidence,)))
    source = replace(artifact.evidence[0].source, license_status="approved-by-ai")
    evidence = replace(artifact.evidence[0], source=source)
    with pytest.raises(ValueError):
        validate_artifact(replace(artifact, evidence=(evidence,)))


def test_artifact_compares_instants_not_timestamp_strings():
    artifact = _artifact()
    # 11:00+01:00 is 10:00Z, equal to created_at; it is not later by lexical order.
    same_instant = replace(artifact, updated_at="2027-01-01T11:00:00+01:00")
    validate_artifact(same_instant)
    earlier = replace(artifact, updated_at="2027-01-01T09:59:00Z")
    with pytest.raises(ValueError):
        validate_artifact(earlier)
