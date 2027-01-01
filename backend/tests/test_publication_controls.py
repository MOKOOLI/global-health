from dataclasses import replace
import hashlib
import pytest
from app.publication_controls import *

H1="a"*64; H2="b"*64
def pub(state=ReportState.PUBLISHED,audience="public"):
    return ReportPublication("pub-1","org-1","report-1",3,H1,state,audience,"2027-01-01T10:00:00Z")

def test_correction_is_manifest_bound_and_immutable():
    c=create_correction(pub(),correction_id="corr-1",replacement_manifest_sha256=H2,reason_code="methodology_error",severity=CorrectionSeverity.MATERIAL,summary="Corrected denominator and estimates.",created_by="editor-1",created_at="2027-01-02T10:00:00Z")
    assert c.prior_manifest_sha256==H1 and c.replacement_manifest_sha256==H2
    with pytest.raises(ValueError,match="different"):
        create_correction(pub(),correction_id="corr-1",replacement_manifest_sha256=H1,reason_code="data_quality_issue",severity=CorrectionSeverity.MINOR,summary="Fix",created_by="editor-1",created_at="2027-01-02T10:00:00Z")
    with pytest.raises(ValueError,match="active"):
        create_correction(pub(ReportState.WITHDRAWN),correction_id="corr-1",replacement_manifest_sha256=H2,reason_code="data_quality_issue",severity=CorrectionSeverity.MINOR,summary="Fix",created_by="editor-1",created_at="2027-01-02T10:00:00Z")

def test_withdrawal_requires_reason_and_public_notice():
    w=create_withdrawal(pub(),withdrawal_id="withdraw-1",reason_code="license_revoked",public_notice="Withdrawn while permissions are reviewed.",created_by="editor-1",created_at="2027-01-02T10:00:00Z")
    assert w.prior_manifest_sha256==H1
    with pytest.raises(ValueError,match="notice"):
        create_withdrawal(pub(),withdrawal_id="withdraw-1",reason_code="material_error",public_notice=" ",created_by="editor-1",created_at="2027-01-02T10:00:00Z")

def test_event_chain_integrity_and_transition_guard():
    a=create_publication_event(event_id="evt-1",organization_id="org-1",publication_id="pub-1",action=PublicationAction.PUBLISH,from_state=ReportState.DRAFT,to_state=ReportState.PUBLISHED,reason_code="initial_release",actor_id="publisher-1",occurred_at="2027-01-01T10:00:00Z")
    b=create_publication_event(event_id="evt-2",organization_id="org-1",publication_id="pub-1",action=PublicationAction.CORRECT,from_state=ReportState.PUBLISHED,to_state=ReportState.CORRECTED,reason_code="methodology_error",actor_id="editor-1",occurred_at="2027-01-02T10:00:00Z",previous_event_sha256=a.event_sha256)
    assert verify_publication_event_chain((a,b),expected_head=b.event_sha256)
    assert not verify_publication_event_chain((a,replace(b,reason_code="tampered")))
    with pytest.raises(ValueError,match="transition"):
        create_publication_event(event_id="evt-3",organization_id="org-1",publication_id="pub-1",action=PublicationAction.PUBLISH,from_state=ReportState.WITHDRAWN,to_state=ReportState.PUBLISHED,reason_code="republish",actor_id="publisher-1",occurred_at="2027-01-03T10:00:00Z")

def test_notification_intent_contains_no_recipient_pii():
    n=create_notification_intent(notification_id="notice-1",organization_id="org-1",publication_id="pub-1",event_id="evt-1",template_code="report_corrected",recipient_group="subscribers",created_at="2027-01-02T10:00:00Z")
    assert n.recipient_group=="subscribers" and not hasattr(n,"email")

def test_public_export_is_content_addressed_and_license_gated():
    data=b'{"report":"example"}'
    m=create_export_manifest(export_id="export-1",organization_id="org-1",publication=pub(),format="json",created_at="2027-01-02T10:00:00Z",content=data,license_statuses=("verified",))
    assert m.content_sha256==hashlib.sha256(data).hexdigest()
    validate_export_manifest(m)
    with pytest.raises(ValueError,match="license"):
        create_export_manifest(export_id="export-2",organization_id="org-1",publication=pub(),format="csv",created_at="2027-01-02T10:00:00Z",content=b"a,b",license_statuses=("unverified",))

def test_internal_export_preserves_unverified_license_and_tenant_boundary():
    m=create_export_manifest(export_id="export-3",organization_id="org-1",publication=pub(audience="internal"),format="pdf",created_at="2027-01-02T10:00:00Z",content=b"internal report",license_statuses=("unverified",))
    assert m.license_statuses==("unverified",)
    with pytest.raises(ValueError,match="organization"):
        create_export_manifest(export_id="export-4",organization_id="org-other",publication=pub(),format="json",created_at="2027-01-02T10:00:00Z",content=b"{}",license_statuses=("verified",))

def test_export_manifest_rejects_tampered_metadata():
    m=create_export_manifest(export_id="export-5",organization_id="org-1",publication=pub(),format="json",created_at="2027-01-02T10:00:00Z",content=b"{}",license_statuses=("verified",))
    with pytest.raises(ValueError,match="integrity"):
        validate_export_manifest(replace(m,content_size_bytes=999))

def test_event_chain_rejects_cross_publication_duplicate_and_reversed_events():
    first=create_publication_event(event_id="evt-a",organization_id="org-1",publication_id="pub-1",action=PublicationAction.PUBLISH,from_state=ReportState.DRAFT,to_state=ReportState.PUBLISHED,reason_code="initial",actor_id="editor-1",occurred_at="2027-01-01T10:00:00Z")
    other=create_publication_event(event_id="evt-b",organization_id="org-1",publication_id="pub-2",action=PublicationAction.PUBLISH,from_state=ReportState.DRAFT,to_state=ReportState.PUBLISHED,reason_code="initial",actor_id="editor-1",occurred_at="2027-01-02T10:00:00Z",previous_event_sha256=first.event_sha256)
    assert not verify_publication_event_chain((first,other))
    assert not verify_publication_event_chain((first,first))
    assert not verify_publication_event_chain((other,first))
    assert not verify_publication_event_chain(())

def test_export_rejects_string_license_input_and_invalid_format_type():
    with pytest.raises(ValueError,match="iterable"):
        create_export_manifest(export_id="export-x",organization_id="org-1",publication=pub(),format="json",created_at="2027-01-02T10:00:00Z",content=b"{}",license_statuses="verified")
    with pytest.raises(ValueError,match="format"):
        create_export_manifest(export_id="export-y",organization_id="org-1",publication=pub(),format=[],created_at="2027-01-02T10:00:00Z",content=b"{}",license_statuses=("verified",))


def test_event_chain_rejects_state_discontinuity_and_events_after_withdrawal():
    first=create_publication_event(event_id="evt-publish",organization_id="org-1",publication_id="pub-1",action=PublicationAction.PUBLISH,from_state=ReportState.DRAFT,to_state=ReportState.PUBLISHED,reason_code="initial",actor_id="publisher-1",occurred_at="2027-01-01T10:00:00Z")
    corrected=create_publication_event(event_id="evt-correct",organization_id="org-1",publication_id="pub-1",action=PublicationAction.CORRECT,from_state=ReportState.PUBLISHED,to_state=ReportState.CORRECTED,reason_code="methodology_error",actor_id="editor-1",occurred_at="2027-01-02T10:00:00Z",previous_event_sha256=first.event_sha256)
    stale_state=create_publication_event(event_id="evt-stale",organization_id="org-1",publication_id="pub-1",action=PublicationAction.CORRECT,from_state=ReportState.PUBLISHED,to_state=ReportState.CORRECTED,reason_code="data_quality_issue",actor_id="editor-2",occurred_at="2027-01-03T10:00:00Z",previous_event_sha256=corrected.event_sha256)
    assert not verify_publication_event_chain((first,corrected,stale_state))

    withdrawn=create_publication_event(event_id="evt-withdraw",organization_id="org-1",publication_id="pub-1",action=PublicationAction.WITHDRAW,from_state=ReportState.PUBLISHED,to_state=ReportState.WITHDRAWN,reason_code="license_revoked",actor_id="publisher-1",occurred_at="2027-01-02T10:00:00Z",previous_event_sha256=first.event_sha256)
    after_withdrawal=create_publication_event(event_id="evt-after-withdraw",organization_id="org-1",publication_id="pub-1",action=PublicationAction.CORRECT,from_state=ReportState.CORRECTED,to_state=ReportState.CORRECTED,reason_code="editorial_clarification",actor_id="editor-1",occurred_at="2027-01-03T10:00:00Z",previous_event_sha256=withdrawn.event_sha256)
    assert not verify_publication_event_chain((first,withdrawn,after_withdrawal))


def test_event_chain_rejects_non_initial_start_and_malformed_head():
    correction=create_publication_event(event_id="evt-orphan",organization_id="org-1",publication_id="pub-1",action=PublicationAction.CORRECT,from_state=ReportState.PUBLISHED,to_state=ReportState.CORRECTED,reason_code="methodology_error",actor_id="editor-1",occurred_at="2027-01-02T10:00:00Z")
    assert not verify_publication_event_chain((correction,))
    first=create_publication_event(event_id="evt-root",organization_id="org-1",publication_id="pub-1",action=PublicationAction.PUBLISH,from_state=ReportState.DRAFT,to_state=ReportState.PUBLISHED,reason_code="initial",actor_id="publisher-1",occurred_at="2027-01-01T10:00:00Z")
    assert not verify_publication_event_chain((first,),expected_head="not-a-digest")


@pytest.mark.parametrize("bad_statuses", [
    (["verified"],),
    (1, "verified"),
    ("verified", "bogus"),
])
def test_export_manifest_rejects_malformed_license_metadata(bad_statuses):
    manifest = create_export_manifest(
        export_id="export-malformed",
        organization_id="org-1",
        publication=pub(),
        format="json",
        created_at="2027-01-02T10:00:00Z",
        content=b"{}",
        license_statuses=("verified",),
    )
    with pytest.raises(ValueError, match="license statuses"):
        validate_export_manifest(replace(manifest, license_statuses=bad_statuses))
