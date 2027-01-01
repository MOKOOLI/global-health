import pytest

from app.tenancy import (
    Principal,
    ROLE_PERMISSIONS,
    allowed_key_scopes,
    authorize,
    scope_matches,
    valid_scope,
)


def test_tenant_authorization_fails_closed_for_missing_or_inactive_membership():
    assert authorize(None, resource_organization_id="org-a", required_scope="reports:read").reason == "authentication_required"
    inactive = Principal("org-a", "member-a", "owner", active=False)
    assert authorize(inactive, resource_organization_id="org-a", required_scope="reports:read").reason == "membership_inactive"


def test_cross_tenant_resource_access_is_denied_for_every_role():
    for role in ROLE_PERMISSIONS:
        principal = Principal("org-a", "member-a", role)
        decision = authorize(principal, resource_organization_id="org-b", required_scope="reports:read")
        assert decision.allowed is False
        assert decision.reason == "organization_boundary"


def test_role_matrix_keeps_viewer_read_only_and_analyst_out_of_admin_controls():
    viewer = Principal("org-a", "m-viewer", "viewer")
    assert authorize(viewer, resource_organization_id="org-a", required_scope="reports:read").allowed
    assert not authorize(viewer, resource_organization_id="org-a", required_scope="reports:create").allowed
    assert not authorize(viewer, resource_organization_id="org-a", required_scope="members:invite").allowed

    analyst = Principal("org-a", "m-analyst", "analyst")
    assert authorize(analyst, resource_organization_id="org-a", required_scope="reports:create").allowed
    assert not authorize(analyst, resource_organization_id="org-a", required_scope="keys:create").allowed


def test_api_key_scopes_can_only_reduce_role_permissions():
    analyst_key = Principal("org-a", "m-analyst", "analyst", key_scopes=frozenset({"reports:read"}))
    assert authorize(analyst_key, resource_organization_id="org-a", required_scope="reports:read").allowed
    assert authorize(analyst_key, resource_organization_id="org-a", required_scope="data:read").reason == "api_key_scope_forbidden"
    assert authorize(analyst_key, resource_organization_id="org-a", required_scope="keys:create").reason == "role_forbidden"

    no_scope_key = Principal("org-a", "m-analyst", "analyst", key_scopes=frozenset())
    assert authorize(no_scope_key, resource_organization_id="org-a", required_scope="reports:read").reason == "api_key_scope_forbidden"


def test_key_scope_issue_validation_rejects_escalation_and_malformed_scopes():
    assert allowed_key_scopes("viewer", {"reports:read"}) == frozenset({"reports:read"})
    with pytest.raises(ValueError):
        allowed_key_scopes("viewer", {"members:invite"})
    with pytest.raises(ValueError):
        allowed_key_scopes("owner", {"*:*"})
    with pytest.raises(ValueError):
        allowed_key_scopes("unknown", {"reports:read"})


def test_scope_wildcard_is_resource_limited_and_never_global():
    assert valid_scope("reports:read")
    assert valid_scope("reports:*")
    assert not valid_scope("*:*")
    assert not valid_scope("Reports:read")
    assert not valid_scope("reports:read:anything")
    assert scope_matches("reports:*", "reports:read")
    assert not scope_matches("reports:*", "keys:read")
    assert not scope_matches("*:*", "reports:read")


def test_invalid_required_scope_and_unknown_role_are_denied():
    bad_role = Principal("org-a", "member-a", "superuser")
    assert authorize(bad_role, resource_organization_id="org-a", required_scope="reports:read").reason == "unknown_role"
    owner = Principal("org-a", "member-a", "owner")
    assert authorize(owner, resource_organization_id="org-a", required_scope="*:*").reason == "invalid_required_scope"
