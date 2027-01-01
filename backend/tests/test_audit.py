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
