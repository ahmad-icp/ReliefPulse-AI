"""Add resource inventory, field teams, assignments, and operational events."""

import sqlalchemy as sa

from alembic import op
from app.models import (
    Assignment,
    AssignmentEvent,
    FieldTeam,
    InventoryItem,
    InventoryTransaction,
    ReliefCenter,
    ServiceCapability,
)

revision = "20260802_03"
down_revision = "20260801_02"
branch_labels = None
depends_on = None

TABLES = (
    ReliefCenter.__table__,
    ServiceCapability.__table__,
    InventoryItem.__table__,
    FieldTeam.__table__,
    Assignment.__table__,
    InventoryTransaction.__table__,
    AssignmentEvent.__table__,
)


def upgrade() -> None:
    bind = op.get_bind()
    assessment_columns = {column["name"] for column in sa.inspect(bind).get_columns("assessments")}
    if "idempotency_key" not in assessment_columns:
        op.add_column("assessments", sa.Column("idempotency_key", sa.String(128), nullable=True))
        op.create_unique_constraint(
            "uq_assessments_idempotency", "assessments", ["idempotency_key"]
        )
    for table in TABLES:
        table.create(bind=bind, checkfirst=True)


def downgrade() -> None:
    bind = op.get_bind()
    for table in reversed(TABLES):
        table.drop(bind=bind, checkfirst=True)
    assessment_columns = {column["name"] for column in sa.inspect(bind).get_columns("assessments")}
    if "idempotency_key" in assessment_columns:
        op.drop_column("assessments", "idempotency_key")
