from dataclasses import replace
import hashlib

import pytest

from app.publication_governance import (
    ExportAudience, PublicationChange, build_export_manifest,
    build_notification_intent, build_publication_change,
    validate_notification_intents, validate_publication_change_history,
)


def event(**overrides):
    values = dict(
        event_id="evt-1", organization_id="org-1", artifact_id="art-1",
        publication_id="pub-1", version_number=2,
        change=PublicationChange.CORRECTED, reason_code="source_correction",
        explanation="Corrected a source attribution after review.",
        actor_id="editor-2", occurred_at="2027-01-01T10:00:00Z",
    )
    values.update(overrides)
    return build_publication_change(**values)


def test_change_event_is_content_addressed_and_verifiable():
    item = event()
    assert len(item.event_hash) == 64
    assert validate_publication_change_history((item,))


def test_event_tampering_is_rejected():
    item = event()
    with pytest.raises(ValueError, match="hash mismatch"):
        validate_publication_change_history((replace(item, explanation="altered"),))


def test_change_chain_links_and_monotonic_timestamps():
    first = event()
    second = event(
        event_id="evt-2", change=PublicationChange.CORRECTED,
        reason_code="methodology_correction",
        previous_event_hash=first.event_hash,
        occurred_at="2027-01-01T11:00:00Z",
    )
    assert validate_publication_change_history((first, second))
    with pytest.raises(ValueError, match="broken"):
        validate_publication_change_history((first, replace(second, previous_event_hash="f" * 64)))


def test_retraction_is_terminal():
    first = event(change=PublicationChange.RETRACTED)
    second = event(
        event_id="evt-2", previous_event_hash=first.event_hash,
        occurred_at="2027-01-01T11:00:00Z",
    )
    with pytest.raises(ValueError, match="after superseding or retraction"):
        validate_publication_change_history((first, second))


def test_superseding_requires_distinct_replacement():
    with pytest.raises(ValueError, match="replacement"):
        event(change=PublicationChange.SUPERSEDED)
    with pytest.raises(ValueError, match="distinct"):
        event(
            change=PublicationChange.SUPERSEDED,
            replacement_publication_id="pub-1",
        )
    item = event(
        change=PublicationChange.SUPERSEDED,
        replacement_publication_id="pub-2",
    )
    assert validate_publication_change_history((item,))


def test_reason_codes_and_required_explanation_are_enforced():
    with pytest.raises(ValueError, match="reason"):
        event(reason_code="free_text_only")
    with pytest.raises(ValueError, match="explanation"):
        event(explanation="  ")


def test_notification_intents_are_idempotent_per_organization():
    digest = hashlib.sha256(b"event").hexdigest()
    base = dict(
        organization_id="org-1", publication_id="pub-1",
        change_event_hash=digest, audience="subscribers", locale="fa",
        created_at="2027-01-01T12:00:00Z",
    )
    one = build_notification_intent(intent_id="n-1", idempotency_key="change-1", **base)
    two = build_notification_intent(intent_id="n-2", idempotency_key="change-1", **base)
    with pytest.raises(ValueError, match="duplicate"):
        validate_notification_intents((one, two))


def test_notification_does_not_accept_unbounded_audience_or_locale():
    digest = hashlib.sha256(b"event").hexdigest()
    args = dict(
        intent_id="n-1", organization_id="org-1", publication_id="pub-1",
        change_event_hash=digest, idempotency_key="key-1",
        created_at="2027-01-01T12:00:00Z",
    )
    with pytest.raises(ValueError, match="audience"):
        build_notification_intent(audience="everyone-with-email", locale="en", **args)
    with pytest.raises(ValueError, match="locale"):
        build_notification_intent(audience="subscribers", locale="fr", **args)


def test_public_export_fails_closed_on_unverified_license():
    digest = hashlib.sha256(b"artifact").hexdigest()
    args = dict(
        export_id="exp-1", organization_id="org-1", artifact_id="art-1",
        version_number=2, publication_id="pub-1",
        publication_manifest_sha256=digest, dataset_snapshot_sha256=digest,
        analysis_provenance_sha256=digest, format="json",
        content_sha256=digest, content_size_bytes=100,
        created_at="2027-01-01T12:00:00Z",
        source_license_statuses=("verified", "unverified"),
    )
    with pytest.raises(ValueError, match="public export blocked"):
        build_export_manifest(audience=ExportAudience.PUBLIC, **args)
    manifest = build_export_manifest(audience=ExportAudience.INTERNAL, **args)
    assert manifest.audience == ExportAudience.INTERNAL


def test_public_export_requires_verified_sources_and_valid_expiry():
    digest = hashlib.sha256(b"artifact").hexdigest()
    args = dict(
        export_id="exp-2", organization_id="org-1", artifact_id="art-1",
        version_number=1, publication_id="pub-1",
        publication_manifest_sha256=digest, dataset_snapshot_sha256=digest,
        analysis_provenance_sha256=digest, format="csv",
        content_sha256=digest, content_size_bytes=20,
        created_at="2027-01-01T12:00:00Z",
        source_license_statuses=("verified",),
    )
    item = build_export_manifest(audience=ExportAudience.PUBLIC, **args)
    assert item.expires_at is None
    with pytest.raises(ValueError, match="expiry"):
        build_export_manifest(
            audience=ExportAudience.PUBLIC, **args,
            expires_at="2027-01-01T11:00:00Z",
        )


def test_export_bounds_and_format_validation():
    digest = hashlib.sha256(b"artifact").hexdigest()
    args = dict(
        export_id="exp-3", organization_id="org-1", artifact_id="art-1",
        version_number=1, publication_id="pub-1",
        publication_manifest_sha256=digest, dataset_snapshot_sha256=digest,
        analysis_provenance_sha256=digest, audience=ExportAudience.INTERNAL,
        content_sha256=digest, content_size_bytes=10,
        created_at="2027-01-01T12:00:00Z",
        source_license_statuses=("unknown",),
    )
    with pytest.raises(ValueError, match="format"):
        build_export_manifest(format="zip", **args)
    with pytest.raises(ValueError, match="100 MB"):
        build_export_manifest(format="pdf", content_size_bytes=100_000_001, **{k:v for k,v in args.items() if k!="content_size_bytes"})
