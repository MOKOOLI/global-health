from dataclasses import replace
from datetime import datetime, timezone

import pytest

from app.audit import GENESIS, build_event, verify_chain


def _event(event_id, previous_hash=GENESIS):
    return build_event(
        event_id=event_id,
        occurred_at=datetime(2027, 1, 1, tzinfo=timezone.utc),
        organization_id="org-a", actor_id="member-a", action="reports:create",
        resource_type="report", resource_id="report-1", outcome="success",
        correlation_id="trace-1", previous_hash=previous_hash,
    )


def test_audit_chain_links_and_verifies_expected_head():
    first = _event("evt-1")
    second = _event("evt-2", first.event_hash)
    assert verify_chain([first, second], expected_head=second.event_hash)


def test_audit_chain_detects_tampering_and_reordering():
    first = _event("evt-1")
    second = _event("evt-2", first.event_hash)
    tampered = replace(second, resource_id="other-report")
    assert not verify_chain([first, tampered])
    assert not verify_chain([second, first])


def test_audit_event_rejects_naive_time_invalid_outcome_and_unbounded_fields():
    with pytest.raises(ValueError):
        build_event(event_id="evt-1", occurred_at=datetime(2027, 1, 1),
                    organization_id="org-a", actor_id="member-a", action="reports:create",
                    resource_type="report", resource_id="r1", outcome="success", correlation_id="c1")
    with pytest.raises(ValueError):
        build_event(event_id="evt-1", occurred_at=datetime.now(timezone.utc),
                    organization_id="org-a", actor_id="member-a", action="reports:create",
                    resource_type="report", resource_id="r1", outcome="pending",
                    correlation_id="c1")
    with pytest.raises(ValueError):
        build_event(event_id="evt-1", occurred_at=datetime.now(timezone.utc),
                    organization_id="org-a", actor_id="member-a", action="reports:create",
                    resource_type="report", resource_id="r1", outcome="success",
                    correlation_id="c1", previous_hash="not-a-hash")
    with pytest.raises(ValueError):
        build_event(event_id="e" * 129, occurred_at=datetime.now(timezone.utc),
                    organization_id="org-a", actor_id="member-a", action="reports:create",
                    resource_type="report", resource_id="r1", outcome="success", correlation_id="c1")


def test_audit_chain_rejects_cross_organization_records_and_duplicate_ids():
    first = _event("evt-1")
    other_org = build_event(
        event_id="evt-2", occurred_at=datetime(2027, 1, 2, tzinfo=timezone.utc),
        organization_id="org-b", actor_id="member-b", action="reports:read",
        resource_type="report", resource_id="report-2", outcome="success",
        correlation_id="trace-2", previous_hash=first.event_hash,
    )
    assert not verify_chain([first, other_org])
    assert not verify_chain([first, first])


def test_audit_chain_rejects_non_monotonic_time_and_malformed_inputs():
    first = build_event(
        event_id="evt-1", occurred_at=datetime(2027, 1, 2, tzinfo=timezone.utc),
        organization_id="org-a", actor_id="member-a", action="reports:create",
        resource_type="report", resource_id="report-1", outcome="success",
        correlation_id="trace-1",
    )
    earlier = build_event(
        event_id="evt-2", occurred_at=datetime(2027, 1, 1, tzinfo=timezone.utc),
        organization_id="org-a", actor_id="member-a", action="reports:update",
        resource_type="report", resource_id="report-1", outcome="success",
        correlation_id="trace-1", previous_hash=first.event_hash,
    )
    assert not verify_chain([first, earlier])
    assert not verify_chain([object()])
    assert not verify_chain([first], expected_head="not-a-digest")
    assert not verify_chain([], expected_head="a" * 64)


def test_audit_chain_rejects_naive_or_malformed_timestamps_even_with_matching_shape():
    first = _event("evt-1")
    assert not verify_chain([replace(first, occurred_at="not-a-date")])
    assert not verify_chain([replace(first, occurred_at="2027-01-01T00:00:00")])


def test_audit_event_builder_rejects_wrong_runtime_types_with_domain_errors():
    common = dict(
        event_id="evt-invalid", organization_id="org-a", actor_id="member-a",
        action="reports:create", resource_type="report", resource_id="r1",
        correlation_id="trace-1",
    )
    with pytest.raises(ValueError, match="outcome"):
        build_event(**common, occurred_at=datetime.now(timezone.utc), outcome=[])
    with pytest.raises(ValueError, match="datetime"):
        build_event(**common, occurred_at="2027-01-01T00:00:00Z", outcome="success")
