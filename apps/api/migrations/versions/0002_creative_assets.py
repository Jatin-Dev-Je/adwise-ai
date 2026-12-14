"""Store workspace-scoped creative versions and observations."""
from alembic import op
import sqlalchemy as sa
revision = "0002_creative_assets"
down_revision = "0001_local_foundation"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table("creative_assets",
                    sa.Column("id", sa.String(32), primary_key=True),
                    sa.Column("workspace_id", sa.String(32), sa.ForeignKey("workspaces.id"), nullable=False),
                    sa.Column("created_at", sa.String(35), nullable=False),
                    sa.Column("name", sa.String(150), nullable=False),
                    sa.Column("digest", sa.String(64), nullable=False),
                    sa.Column("kind", sa.String(12), nullable=False),
                    sa.Column("mime", sa.String(40), nullable=False),
                    sa.Column("original", sa.LargeBinary, nullable=False),
                    sa.Column("poster", sa.LargeBinary, nullable=True),
                    sa.Column("observations", sa.JSON, nullable=False),
                    sa.UniqueConstraint("workspace_id","digest"))
    op.create_index("ix_creative_assets_workspace_id", "creative_assets", ["workspace_id"])


def downgrade():
    op.drop_table("creative_assets")
