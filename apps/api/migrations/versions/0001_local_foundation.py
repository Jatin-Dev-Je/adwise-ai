"""Build the initial workspace, ingestion and analysis schema."""
from alembic import op
import sqlalchemy as sa

revision = "0001_local_foundation"
down_revision = None
branch_labels = None
depends_on = None


def upgrade():
    def string(name, length, **kwargs):
        return sa.Column(name, sa.String(length), nullable=kwargs.pop("nullable", False), **kwargs)

    def ident():
        return string("id", 32, primary_key=True)

    def workspace():
        return sa.Column("workspace_id", sa.String(32), sa.ForeignKey("workspaces.id"), nullable=False)

    op.create_table("browser_sessions", string("id", 64, primary_key=True), string("created_at", 35),
                    sa.Column("expires_at", sa.Integer, nullable=False))
    op.create_table("workspaces", ident(), sa.Column("owner", sa.String(64), sa.ForeignKey("browser_sessions.id"), nullable=False),
                    string("created_at", 35), sa.Column("dataset_version", sa.Integer, nullable=False),
                    sa.Column("demo", sa.Boolean, nullable=False), sa.Column("profile", sa.JSON, nullable=False),
                    sa.Column("goals", sa.JSON, nullable=False))
    op.create_index("ix_workspaces_owner", "workspaces", ["owner"])
    op.create_table("import_jobs", ident(), workspace(), string("filename", 160), string("digest", 64),
                    sa.Column("raw", sa.LargeBinary, nullable=False), string("status", 20), string("created_at", 35),
                    sa.Column("dataset_version", sa.Integer), sa.Column("info", sa.JSON, nullable=False))
    op.create_index("ix_import_jobs_workspace_id", "import_jobs", ["workspace_id"])
    op.create_index("ix_imports_owner_hash", "import_jobs", ["workspace_id", "digest"])
    op.create_table("performance_records", ident(), workspace(),
                    sa.Column("import_id", sa.String(32), sa.ForeignKey("import_jobs.id"), nullable=False),
                    string("row_key", 64), string("report_date", 10), string("available_on", 10),
                    sa.Column("payload", sa.JSON, nullable=False), sa.UniqueConstraint("workspace_id", "row_key"))
    op.create_index("ix_performance_records_import_id", "performance_records", ["import_id"])
    op.create_index("ix_perf_workspace_date", "performance_records", ["workspace_id", "report_date"])
    for name in ("budget_scenarios", "agent_runs"):
        fields = [ident(), workspace(), string("created_at", 35), sa.Column("dataset_version", sa.Integer, nullable=False),
                  sa.Column("result", sa.JSON, nullable=False)]
        fields.extend([string("name", 100), sa.Column("inputs", sa.JSON, nullable=False)] if name=="budget_scenarios"
                      else [string("question", 500)])
        op.create_table(name, *fields)
        op.create_index(f"ix_{name}_workspace_id", name, ["workspace_id"])
    op.create_table("recommendation_reviews", ident(), workspace(), string("recommendation_id", 64),
                    string("decision", 20), string("changed_at", 35), sa.UniqueConstraint("workspace_id", "recommendation_id"))
    op.create_index("ix_recommendation_reviews_workspace_id", "recommendation_reviews", ["workspace_id"])


def downgrade():
    for name in ("recommendation_reviews", "agent_runs", "budget_scenarios", "performance_records",
                 "import_jobs", "workspaces", "browser_sessions"):
        op.drop_table(name)
