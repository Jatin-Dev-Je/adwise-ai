# Database schema

| Table | Purpose and ownership |
| --- | --- |
| browser_sessions | Server-issued opaque browser identity, stored as a hashed token with expiry |
| workspaces | Browser owner, profile, goals, synthetic flag and dataset version |
| import_jobs | Workspace-owned original bytes, content digest, mapping and import status |
| performance_records | Workspace and source import foreign keys, publication and delivery dates, canonical payload and unique row grain |
| budget_scenarios | Workspace inputs and result snapshot, separately pinned to dataset version |
| recommendation_reviews | Workspace and recommendation key, with decision and update time |
| agent_runs | Workspace, version, question, bounded tool events, references and response |
| creative_assets | Workspace, asset content version, inspection provenance, retained content and poster |
| ai_workspace_settings | Workspace consent, provider mode, and cumulative spending, reservations and limit |
| ai_usage | One reservation and metering record per provider attempt |
| ai_step_cache | Scope and version-sensitive validated tool steps |
| recommendation_events | Append-only manager decision, amount, evidence snapshot and implementation notes |

An import commit increments the workspace version and inserts normalized rows in
one transaction. Conflicting overlaps abort. Rollback changes the version and
removes that import's active records while preserving its original input and
audit metadata. Versions identify snapshots used for stored scenarios. They
do not reconstruct all prior analytical views automatically.

SQLite is the default. Alembic provides four schema migrations. Supabase Auth,
shared membership and PostgreSQL RLS remain production requirements.
