"""Create durable per-organization audit chains.

Revision ID: 0002_audit_store
"""
from alembic import op
import sqlalchemy as sa

revision = "0002_audit_store"
down_revision = "0001_baseline"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "audit_chain_head",
        sa.Column("organization_id", sa.String(length=128), primary_key=True),
        sa.Column("last_sequence", sa.BigInteger(), nullable=False, server_default="0"),
        sa.Column("head_hash", sa.String(length=64), nullable=False, server_default="0000000000000000000000000000000000000000000000000000000000000000"),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
    )
    op.create_table(
        "audit_log_event",
        sa.Column("event_id", sa.String(length=128), primary_key=True),
        sa.Column("organization_id", sa.String(length=128), nullable=False),
        sa.Column("sequence", sa.BigInteger(), nullable=False),
        sa.Column("occurred_at", sa.String(length=40), nullable=False),
        sa.Column("actor_id", sa.String(length=128), nullable=False),
        sa.Column("action", sa.String(length=128), nullable=False),
        sa.Column("resource_type", sa.String(length=128), nullable=False),
        sa.Column("resource_id", sa.String(length=128), nullable=False),
        sa.Column("outcome", sa.String(length=16), nullable=False),
        sa.Column("correlation_id", sa.String(length=128), nullable=False),
        sa.Column("previous_hash", sa.String(length=64), nullable=False),
        sa.Column("event_hash", sa.String(length=64), nullable=False, unique=True),
        sa.UniqueConstraint("organization_id", "sequence", name="uq_audit_org_sequence"),
    )
    op.create_index("ix_audit_log_event_organization_id", "audit_log_event", ["organization_id"])
    op.create_index("ix_audit_org_occurred", "audit_log_event", ["organization_id", "occurred_at"])


def downgrade() -> None:
    # Audit evidence is intentionally never dropped by an automated downgrade.
    raise RuntimeError("Audit history is retained; use a reviewed forward migration.")
