"""ensure one test attempt per test in a set attempt

Revision ID: c4a1d980e5b2
Revises: 98e4e93b49d2
Create Date: 2026-12-07 09:20:00.000000

"""
from alembic import op


# revision identifiers, used by Alembic.
revision = "c4a1d980e5b2"
down_revision = "98e4e93b49d2"
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table("test_attempts", schema=None) as batch_op:
        batch_op.create_unique_constraint(
            "uq_test_attempt_set_run_test",
            ["book_test_set_attempt_id", "test_id"],
        )


def downgrade():
    with op.batch_alter_table("test_attempts", schema=None) as batch_op:
        batch_op.drop_constraint(
            "uq_test_attempt_set_run_test",
            type_="unique",
        )
