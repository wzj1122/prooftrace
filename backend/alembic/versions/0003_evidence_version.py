"""add evidence optimistic locking and review failure state

Revision ID: e1a42d7c9b10
Revises: 9c4f20a71d22
"""
from alembic import op
import sqlalchemy as sa

revision = "e1a42d7c9b10"
down_revision = "9c4f20a71d22"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("evidence") as batch:
        batch.add_column(sa.Column("version", sa.Integer(), nullable=False, server_default="1"))
    with op.batch_alter_table("review_sessions") as batch:
        batch.add_column(sa.Column("review_error", sa.Text(), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("review_sessions") as batch:
        batch.drop_column("review_error")
    with op.batch_alter_table("evidence") as batch:
        batch.drop_column("version")
