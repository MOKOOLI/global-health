from datetime import datetime, timedelta, timezone
import pytest

from app.invitations import accept_invitation, create_invitation, revoke_invitation


NOW = datetime(2027, 1, 1, tzinfo=timezone.utc)


def _create(**overrides):
    values = dict(invitation_id="invite-1", organization_id="org-a",
                  email="Researcher@Example.org", role="analyst", now=NOW)
    values.update(overrides)
    return create_invitation(**values)


def test_invitation_stores_only_digest_and_accepts_matching_email_once():
    invitation, token = _create()
    assert token not in invitation.token_digest
    accepted = accept_invitation(invitation, token=token, email="researcher@example.org", now=NOW)
    assert accepted.status == "accepted"
    assert accepted.accepted_at == NOW
    with pytest.raises(ValueError):
        accept_invitation(accepted, token=token, email="researcher@example.org", now=NOW)


def test_invitation_rejects_wrong_token_email_expiry_and_revocation():
    invitation, token = _create()
    with pytest.raises(ValueError):
        accept_invitation(invitation, token="wrong", email="researcher@example.org", now=NOW)
    with pytest.raises(ValueError):
        accept_invitation(invitation, token=token, email="attacker@example.org", now=NOW)
    with pytest.raises(ValueError):
        accept_invitation(invitation, token=token, email="researcher@example.org",
                          now=NOW + timedelta(days=7))
    revoked = revoke_invitation(invitation)
    with pytest.raises(ValueError):
        accept_invitation(revoked, token=token, email="researcher@example.org", now=NOW)


def test_invitation_role_and_lifetime_are_restricted():
    with pytest.raises(ValueError):
        _create(role="owner")
    with pytest.raises(ValueError):
        _create(lifetime=timedelta(days=15))
    with pytest.raises(ValueError):
        _create(lifetime=timedelta(seconds=0))
