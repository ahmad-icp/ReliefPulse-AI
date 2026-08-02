"""Add human-supervised duplicate candidates and decisions."""

from alembic import op

from app.models import DuplicateCandidate, DuplicateDecision

revision = "20260801_02"
down_revision = "20260801_01"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    DuplicateCandidate.__table__.create(bind=bind, checkfirst=True)
    DuplicateDecision.__table__.create(bind=bind, checkfirst=True)


def downgrade() -> None:
    bind = op.get_bind()
    DuplicateDecision.__table__.drop(bind=bind, checkfirst=True)
    DuplicateCandidate.__table__.drop(bind=bind, checkfirst=True)
