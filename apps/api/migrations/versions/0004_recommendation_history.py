"""Record append-only manager decisions and their evidence snapshots."""
from alembic import op
import sqlalchemy as sa
revision="0004_recommendation_history"
down_revision="0003_ai_settings"
branch_labels=None
depends_on=None

def upgrade():
    op.create_table("recommendation_events",
        sa.Column("id",sa.String(32),primary_key=True),
        sa.Column("workspace_id",sa.String(32),sa.ForeignKey("workspaces.id"),nullable=False),
        sa.Column("recommendation_id",sa.String(64),nullable=False),
        sa.Column("decision",sa.String(20),nullable=False),
        sa.Column("created_at",sa.String(35),nullable=False),
        sa.Column("snapshot",sa.JSON,nullable=False),
        sa.Column("details",sa.JSON,nullable=False))
    op.create_index("ix_recommendation_events_workspace_id","recommendation_events",["workspace_id"])

def downgrade():
    op.drop_table("recommendation_events")
