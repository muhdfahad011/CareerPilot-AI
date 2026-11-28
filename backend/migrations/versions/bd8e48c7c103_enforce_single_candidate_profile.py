"""enforce single candidate profile

Revision ID: bd8e48c7c103
Revises:
Create Date: 2026-11-28 15:56:38.969974

"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "bd8e48c7c103"
down_revision: Union[str, Sequence[str], None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Enforce a single candidate profile at database level."""

    with op.batch_alter_table("candidates") as batch_op:
        batch_op.add_column(
            sa.Column(
                "profile_key",
                sa.Integer(),
                server_default="1",
                nullable=False,
            )
        )

        batch_op.create_unique_constraint(
            "uq_candidates_profile_key",
            ["profile_key"],
        )

        batch_op.create_check_constraint(
            "ck_candidates_single_profile_key",
            "profile_key = 1",
        )


def downgrade() -> None:
    """Remove the single-profile database constraints."""

    with op.batch_alter_table("candidates") as batch_op:
        batch_op.drop_constraint(
            "ck_candidates_single_profile_key",
            type_="check",
        )

        batch_op.drop_constraint(
            "uq_candidates_profile_key",
            type_="unique",
        )

        batch_op.drop_column("profile_key")