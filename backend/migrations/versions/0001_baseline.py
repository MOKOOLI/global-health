"""Baseline the SQLAlchemy schema for new and existing deployments.

For an existing database, this baseline creates missing tables but does not alter
existing table definitions. Before stamping an existing database, compare its
schema with the checked-in models and resolve drift explicitly.
"""
from alembic import op

from app.db import Base
from app import models  # noqa: F401

revision = "0001_baseline"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    # create_all is intentionally used only for the one-time baseline. Future
    # schema changes must use explicit, reviewed Alembic operations.
    Base.metadata.create_all(bind=op.get_bind())


def downgrade() -> None:
    # A baseline may represent a pre-existing production database. Dropping
    # every table here would be destructive; use a forward corrective migration.
    pass
