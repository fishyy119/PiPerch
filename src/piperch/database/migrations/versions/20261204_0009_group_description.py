"""为本地分组保存可选的介绍。"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "20261204_0009"
down_revision: str | None = "20261109_0008"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("artwork_groups", sa.Column("description", sa.Text(), nullable=True))


def downgrade() -> None:
    op.drop_column("artwork_groups", "description")
