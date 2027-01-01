from dataclasses import replace

import pytest

from app.source_audit import (
    AuditAction, Decision, SourceAssessmentSnapshot, append_source_event,
    audit_chain_head, compare_source_assessments, verify_source_audit_chain,
)

D1 = "1" * 64
D2 = "2" * 64
T1 = "2027-01-01T10:00:00Z"
T2 = "2027-01-01T10:01:00Z"


def append(events=(), **overrides):
    values = dict(
        event_id="evt-1", source_id="provider-a", action=AuditAction.ASSESSED,
        decision=Decision.INCLUDE, reason_codes=("assessment_completed",),
        assessment_digest=D1, occurred_at=T1, actor_ref="reviewer-ref-1",
    )
    values.update(overrides)
    return append_source_event(events, **values)


def snapshot(**overrides):
    values = dict(
        source_id="provider-a", assessment_digest=D1, operational_status="ready",
        provenance_score=100, freshness_score=80, coverage_score=100,
        continuity_score=88, license_status="verified", reasons=(),
    )
    values.update(overrides)
    return SourceAssessmentSnapshot(**values)


def test_append_and_verify_single_event_and_chain_head():
    chain = append()
    assert len(chain) == 1
    assert verify_source_audit_chain(chain) == chain
    assert audit_chain_head(chain) == chain[-1].event_digest
    assert chain[0].previous_digest == "0" * 64


def test_append_is_immutable_and_links_previous_event():
    first = append()
    second = append(
        first, event_id="evt-2", action=AuditAction.REVIEW_REQUESTED,
        decision=Decision.REVIEW, reason_codes=("manual_quality_review",),
        occurred_at=T2,
    )
    assert len(first) == 1
    assert len(second) == 2
    assert second[1].previous_digest == first[0].event_digest
    assert verify_source_audit_chain(second) == second


def test_rejects_duplicate_event_id_and_non_monotonic_time():
    first = append()
    with pytest.raises(ValueError, match="duplicate"):
        append(first, occurred_at=T2)
    with pytest.raises(ValueError, match="increasing"):
        append(first, event_id="evt-2", occurred_at=T1)


def test_rejects_mixed_source_chains():
    first = append()
    with pytest.raises(ValueError, match="mixed source"):
        append_source_event(
            first, event_id="evt-2", source_id="provider-b",
            action=AuditAction.ASSESSED, decision=Decision.INCLUDE,
            reason_codes=("assessment_completed",), assessment_digest=D1,
            occurred_at=T2, actor_ref="reviewer-ref-1",
        )


@pytest.mark.parametrize("mutator", [
    lambda event: replace(event, decision=Decision.EXCLUDE),
    lambda event: replace(event, assessment_digest=D2),
    lambda event: replace(event, previous_digest=D2),
    lambda event: replace(event, event_digest=D2),
    lambda event: replace(event, reason_codes=("source_withdrawn",)),
])
def test_detects_event_tampering(mutator):
    chain = append()
    with pytest.raises(ValueError):
        verify_source_audit_chain((mutator(chain[0]),))


def test_rejects_unknown_reason_codes_and_sensitive_freeform_actor_data():
    with pytest.raises(ValueError, match="reason code"):
        append(reason_codes=("someone@example.com",))
    with pytest.raises(ValueError, match="actor_ref"):
        append(actor_ref="reviewer@example.com")


def test_assessment_comparison_reports_independent_field_changes():
    before = snapshot()
    after = snapshot(
        assessment_digest=D2, operational_status="review",
        freshness_score=30, license_status="unverified",
        reasons=("stale_source",),
    )
    changes = compare_source_assessments(before, after)
    assert {item.field for item in changes} == {
        "assessment_digest", "operational_status", "freshness_score",
        "license_status", "reasons",
    }
    assert next(x for x in changes if x.field == "license_status").significance == "publication_gate"


def test_comparison_does_not_collapse_dimensions_into_single_score():
    before = snapshot()
    after = snapshot(coverage_score=70, continuity_score=40)
    changes = compare_source_assessments(before, after)
    assert [(x.field, x.significance) for x in changes] == [
        ("coverage_score", "surveillance"), ("continuity_score", "surveillance")
    ]


def test_comparison_requires_same_source_and_valid_snapshots():
    with pytest.raises(ValueError, match="different sources"):
        compare_source_assessments(snapshot(), snapshot(source_id="other"))
    with pytest.raises(ValueError, match="SHA-256"):
        compare_source_assessments(snapshot(), snapshot(assessment_digest="bad"))


def test_empty_chain_has_genesis_head():
    assert verify_source_audit_chain(()) == ()
    assert audit_chain_head(()) == "0" * 64
