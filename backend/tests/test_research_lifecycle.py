from dataclasses import replace
import pytest

from app.research_lifecycle import (
    ArtifactVersion, PublicationAudience, ReviewDecision, ReviewRecord,
    compare_versions, publish_version, validate_review, validate_version_history,
)

H1 = "a" * 64
H2 = "b" * 64
H3 = "c" * 64
H4 = "d" * 64


def _versions():
    one = ArtifactVersion("report-1", "org-1", 1, None, H1, H2, (H3,),
                          "2027-01-01T10:00:00Z", "author-1", "Initial evidence review")
    two = ArtifactVersion("report-1", "org-1", 2, H1, H4, H3, (H3, H2),
                          "2027-01-02T10:00:00Z", "author-2", "Updated dataset and methods")
    return one, two


def _review(version, decision=ReviewDecision.APPROVED, reviewer="reviewer-1",
            codes=("methods_clear", "evidence_sufficient", "limitations_disclosed")):
    return ReviewRecord("review-1", version.artifact_id, version.version_number,
                        version.manifest_sha256, reviewer, decision, codes,
                        "2027-01-03T10:00:00Z")


def test_version_history_requires_contiguous_parent_linked_immutable_versions():
    first, second = _versions()
    assert validate_version_history((first, second))
    with pytest.raises(ValueError, match="parent"):
        validate_version_history((first, replace(second, parent_manifest_sha256=H2)))
    with pytest.raises(ValueError, match="contiguous"):
        validate_version_history((replace(first, version_number=2),))
    with pytest.raises(ValueError, match="organization"):
        validate_version_history((first, replace(second, organization_id="org-other")))


def test_version_history_rejects_duplicate_or_malformed_hashes_and_time_reversal():
    first, second = _versions()
    with pytest.raises(ValueError, match="duplicate manifest"):
        validate_version_history((first, replace(second, manifest_sha256=H1)))
    with pytest.raises(ValueError, match="SHA-256"):
        validate_version_history((replace(first, methodology_sha256="bad"),))
    with pytest.raises(ValueError, match="non-decreasing"):
        validate_version_history((first, replace(second, created_at="2026-12-31T00:00:00Z")))


def test_version_comparison_explains_evidence_and_methodology_changes():
    first, second = _versions()
    result = compare_versions(first, second)
    assert result.added_evidence == (H2,)
    assert result.removed_evidence == ()
    assert result.methodology_changed is True
    with pytest.raises(ValueError, match="organizations"):
        compare_versions(first, replace(second, organization_id="org-2"))


def test_review_must_match_exact_manifest_and_version():
    first, _ = _versions()
    validate_review(_review(first), first)
    with pytest.raises(ValueError, match="stale"):
        validate_review(replace(_review(first), manifest_sha256=H4), first)
    with pytest.raises(ValueError, match="blocking"):
        validate_review(_review(first, codes=("needs_evidence",)), first)


def test_publication_requires_approval_four_eyes_and_complete_disclosures():
    first, _ = _versions()
    review = _review(first)
    record = publish_version(
        first, review, publisher_id="publisher-1", published_at="2027-01-04T10:00:00Z",
        audience=PublicationAudience.PUBLIC,
        disclosures=("methodology", "evidence_types", "coverage", "limitations"),
        license_statuses=("verified",),
    )
    assert record.audience == PublicationAudience.PUBLIC
    with pytest.raises(ValueError, match="different people"):
        publish_version(
            first, review, publisher_id="reviewer-1", published_at="2027-01-04T10:00:00Z",
            audience=PublicationAudience.PUBLIC,
            disclosures=("methodology", "evidence_types", "coverage", "limitations"),
            license_statuses=("verified",),
        )
    with pytest.raises(ValueError, match="approved"):
        publish_version(
            first, _review(first, ReviewDecision.CHANGES_REQUESTED,
                           codes=("needs_method_revision",)),
            publisher_id="publisher-1", published_at="2027-01-04T10:00:00Z",
            audience=PublicationAudience.PUBLIC,
            disclosures=("methodology", "evidence_types", "coverage", "limitations"),
            license_statuses=("verified",),
        )


def test_publication_fails_closed_for_unverified_sources_but_internal_is_allowed():
    first, _ = _versions()
    args = dict(
        publisher_id="publisher-1", published_at="2027-01-04T10:00:00Z",
        disclosures=("methodology", "evidence_types", "coverage", "limitations"),
        license_statuses=("unverified",),
    )
    with pytest.raises(ValueError, match="license"):
        publish_version(first, _review(first), audience=PublicationAudience.PUBLIC, **args)
    internal = publish_version(first, _review(first), audience=PublicationAudience.INTERNAL, **args)
    assert internal.license_statuses == ("unverified",)


def test_publication_requires_complete_disclosures_and_timezone_aware_time():
    first, _ = _versions()
    with pytest.raises(ValueError, match="disclosures"):
        publish_version(
            first, _review(first), publisher_id="publisher-1",
            published_at="2027-01-04T10:00:00Z", audience=PublicationAudience.PUBLIC,
            disclosures=("methodology", "coverage", "limitations"),
            license_statuses=("verified",),
        )
    with pytest.raises(ValueError, match="timezone"):
        publish_version(
            first, _review(first), publisher_id="publisher-1",
            published_at="2027-01-04T10:00:00", audience=PublicationAudience.PUBLIC,
            disclosures=("methodology", "evidence_types", "coverage", "limitations"),
            license_statuses=("verified",),
        )
