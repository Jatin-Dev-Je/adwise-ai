"""Add scoped AI settings, transactional usage and validated routing cache."""
from alembic import op
import sqlalchemy as sa

revision = "0003_ai_settings"
down_revision = "0002_creative_assets"
branch_labels = None
depends_on = None

def workspace(primary_key=False):
    return sa.Column("workspace_id",sa.String(32),sa.ForeignKey("workspaces.id"),nullable=False,primary_key=primary_key)

def upgrade():
    op.create_table("ai_workspace_settings",workspace(True),
        sa.Column("mode",sa.String(12),nullable=False),sa.Column("consent",sa.Boolean,nullable=False),
        *[sa.Column(column,sa.BigInteger,nullable=False) for column in ("limit_micros","spent_micros","reserved_micros")])
    op.create_table("ai_usage",workspace(),sa.Column("id",sa.String(32),primary_key=True),
        sa.Column("created_at",sa.String(35),nullable=False),sa.Column("mode",sa.String(12),nullable=False),
        sa.Column("model",sa.String(100),nullable=False),sa.Column("status",sa.String(48),nullable=False),
        sa.Column("reserved_micros",sa.BigInteger,nullable=False),sa.Column("cost_micros",sa.BigInteger),
        *[sa.Column(column,sa.Integer) for column in ("input_tokens","output_tokens","reasoning_tokens","latency_ms")])
    op.create_index("ix_ai_usage_workspace_id","ai_usage",["workspace_id"])
    op.create_table("ai_step_cache",workspace(),sa.Column("id",sa.String(64),primary_key=True),
                    sa.Column("step",sa.JSON,nullable=False))
    op.create_index("ix_ai_step_cache_workspace_id","ai_step_cache",["workspace_id"])

def downgrade():
    op.drop_table("ai_step_cache")
    op.drop_table("ai_usage")
    op.drop_table("ai_workspace_settings")
