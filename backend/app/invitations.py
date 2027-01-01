"""Single-use organization invitation primitives; persistence is intentionally external."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
import hashlib
import hmac
import secrets

INVITABLE_ROLES = frozenset({"admin", "analyst", "viewer"})
MAX_INVITATION_LIFETIME = timedelta(days=14)


@dataclass(frozen=True, slots=True)
class Invitation:
    invitation_id: str
    organization_id: str
    email_normalized: str
    role: str
    token_digest: str
    created_at: datetime
    expires_at: datetime
    status: str = "pending"
    accepted_at: datetime | None = None


def normalize_email(email: str) -> str:
    if not isinstance(email, str) or len(email) > 254 or email.count("@") != 1:
        raise ValueError("invalid email")
    local, domain = email.strip().rsplit("@", 1)
    if not local or not domain or any(ch.isspace() for ch in email):
        raise ValueError("invalid email")
    return f"{local}@{domain}".casefold()


def create_invitation(
    *,
    invitation_id: str,
    organization_id: str,
    email: str,
    role: str,
    now: datetime,
    lifetime: timedelta = timedelta(days=7),
) -> tuple[Invitation, str]:
    if not invitation_id or not organization_id:
        raise ValueError("invitation and organization identifiers are required")
    if role not in INVITABLE_ROLES:
        raise ValueError("role cannot be invited")
    if now.tzinfo is None or now.utcoffset() is None:
        raise ValueError("now must be timezone-aware")
    if lifetime <= timedelta(0) or lifetime > MAX_INVITATION_LIFETIME:
        raise ValueError("invitation lifetime must be within 1 second and 14 days")
    token = secrets.token_urlsafe(32)
    created = now.astimezone(timezone.utc)
    record = Invitation(
        invitation_id=invitation_id,
        organization_id=organization_id,
        email_normalized=normalize_email(email),
        role=role,
        token_digest=hashlib.sha256(token.encode("utf-8")).hexdigest(),
        created_at=created,
        expires_at=created + lifetime,
    )
    return record, token


def accept_invitation(
    invitation: Invitation,
    *,
    token: str,
    email: str,
    now: datetime,
) -> Invitation:
    """Return an accepted copy; caller must atomically persist the state transition."""
    if now.tzinfo is None or now.utcoffset() is None:
        raise ValueError("now must be timezone-aware")
    if invitation.status != "pending":
        raise ValueError("invitation is not pending")
    current = now.astimezone(timezone.utc)
    if current >= invitation.expires_at:
        raise ValueError("invitation expired")
    if not isinstance(token, str) or not hmac.compare_digest(
        invitation.token_digest, hashlib.sha256(token.encode("utf-8")).hexdigest()
    ):
        raise ValueError("invalid invitation token")
    if normalize_email(email) != invitation.email_normalized:
        raise ValueError("invitation email mismatch")
    return Invitation(
        invitation_id=invitation.invitation_id,
        organization_id=invitation.organization_id,
        email_normalized=invitation.email_normalized,
        role=invitation.role,
        token_digest=invitation.token_digest,
        created_at=invitation.created_at,
        expires_at=invitation.expires_at,
        status="accepted",
        accepted_at=current,
    )


def revoke_invitation(invitation: Invitation) -> Invitation:
    if invitation.status != "pending":
        raise ValueError("only pending invitations can be revoked")
    return Invitation(
        invitation_id=invitation.invitation_id,
        organization_id=invitation.organization_id,
        email_normalized=invitation.email_normalized,
        role=invitation.role,
        token_digest=invitation.token_digest,
        created_at=invitation.created_at,
        expires_at=invitation.expires_at,
        status="revoked",
    )
