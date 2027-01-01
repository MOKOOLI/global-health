"""Deny-by-default organization authorization policy primitives.

This module is deliberately storage- and framework-independent. It is a policy
foundation for later tenant-backed routes, not proof of tenant isolation today.
The tenant identifier passed to authorize() must come from a server-loaded
resource, never directly from a request's organization_id field.
"""
from __future__ import annotations

from dataclasses import dataclass
import re

ROLES = frozenset({"owner", "admin", "analyst", "viewer"})

# Scope strings use resource:action. These are role ceilings, not grants to
# individual API keys. A key's own scopes can only narrow this role ceiling.
ROLE_PERMISSIONS: dict[str, frozenset[str]] = {
    "owner": frozenset({
        "organization:read", "organization:update", "organization:delete",
        "members:read", "members:invite", "members:update", "members:remove",
        "keys:read", "keys:create", "keys:revoke",
        "workspace:read", "workspace:create", "workspace:update", "workspace:delete",
        "reports:read", "reports:create", "reports:update", "reports:delete",
        "data:read", "exports:create",
    }),
    "admin": frozenset({
        "organization:read", "organization:update",
        "members:read", "members:invite", "members:update", "members:remove",
        "keys:read", "keys:create", "keys:revoke",
        "workspace:read", "workspace:create", "workspace:update", "workspace:delete",
        "reports:read", "reports:create", "reports:update", "reports:delete",
        "data:read", "exports:create",
    }),
    "analyst": frozenset({
        "organization:read", "members:read",
        "workspace:read", "workspace:create", "workspace:update",
        "reports:read", "reports:create", "reports:update",
        "data:read", "exports:create",
    }),
    "viewer": frozenset({
        "organization:read", "workspace:read", "reports:read", "data:read",
    }),
}

_SCOPE_RE = re.compile(r"^[a-z][a-z0-9_-]*:(?:[a-z][a-z0-9_-]*|\*)$")


@dataclass(frozen=True, slots=True)
class Principal:
    """Authenticated membership context loaded by trusted server-side code."""

    organization_id: str
    member_id: str
    role: str
    active: bool = True
    # None means a human session with no API-key scope restriction.
    # An empty set means an API key with no granted scopes (deny all).
    key_scopes: frozenset[str] | None = None


@dataclass(frozen=True, slots=True)
class AuthorizationDecision:
    allowed: bool
    reason: str


def valid_scope(scope: str) -> bool:
    """Accept exact scopes or resource-wide wildcards; reject global wildcards."""
    return bool(_SCOPE_RE.fullmatch(scope)) and scope != "*:*"


def scope_matches(granted: str, required: str) -> bool:
    if not valid_scope(granted) or not valid_scope(required):
        return False
    if granted == required:
        return True
    resource, action = required.split(":", 1)
    granted_resource, granted_action = granted.split(":", 1)
    return granted_resource == resource and granted_action == "*"


def authorize(
    principal: Principal | None,
    *,
    resource_organization_id: str,
    required_scope: str,
) -> AuthorizationDecision:
    """Evaluate active membership, tenant boundary, role ceiling and key scope."""
    if principal is None:
        return AuthorizationDecision(False, "authentication_required")
    if not principal.active:
        return AuthorizationDecision(False, "membership_inactive")
    if not principal.organization_id or not principal.member_id:
        return AuthorizationDecision(False, "invalid_principal")
    if principal.role not in ROLES:
        return AuthorizationDecision(False, "unknown_role")
    if not valid_scope(required_scope):
        return AuthorizationDecision(False, "invalid_required_scope")
    if principal.organization_id != resource_organization_id:
        return AuthorizationDecision(False, "organization_boundary")
    if required_scope not in ROLE_PERMISSIONS[principal.role]:
        return AuthorizationDecision(False, "role_forbidden")
    if principal.key_scopes is not None and not any(
        scope_matches(granted, required_scope) for granted in principal.key_scopes
    ):
        return AuthorizationDecision(False, "api_key_scope_forbidden")
    return AuthorizationDecision(True, "allowed")


def allowed_key_scopes(role: str, requested_scopes: set[str] | frozenset[str]) -> frozenset[str]:
    """Validate that requested key scopes do not exceed the member's role ceiling."""
    if role not in ROLES:
        raise ValueError("unknown role")
    requested = frozenset(requested_scopes)
    if any(not valid_scope(scope) for scope in requested):
        raise ValueError("invalid scope")
    ceiling = ROLE_PERMISSIONS[role]
    # Wildcards are intentionally not issued yet; explicit scopes are easier to audit.
    if any(scope not in ceiling for scope in requested):
        raise ValueError("requested scopes exceed role permissions")
    return requested
