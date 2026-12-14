# API documentation

Running API reference at `http://127.0.0.1:8000/docs`. The web app proxies
`/api` to FastAPI and the server checks the session cookie and workspace owner.

| Operations | Endpoint prefix |
| --- | --- |
| Bootstrap a local session and list owned workspaces | `POST /api/session` |
| Create workspace | `POST /api/workspaces` |
| Workspace context | `PUT /api/workspaces/{wid}/settings` |
| Metrics and provenance | `GET /api/workspaces/{wid}/analysis` |
| Imports | `/api/workspaces/{wid}/imports` |
| Simulations and saved scenarios | `/api/workspaces/{wid}/plan`, `/scenarios` |
| Record recommendation review | `PUT /api/workspaces/{wid}/recommendations/{id}` |
| Analyst runs and creative observations | `/api/workspaces/{wid}/analyst`, `/creatives` |
| Experiment feasibility | `POST /api/workspaces/{wid}/experiments/design` |
| Export | `GET /api/workspaces/{wid}/report.csv`, `GET /api/template.csv`, `GET /api/demo.csv` |

Analyst follow-ups use `previous_run_id` from the same workspace and report
version. `GET /api/workspaces/{wid}/ai-settings` returns provider configuration
and recorded usage. `PUT` updates the provider, consent and spending limit.
`GET /api/workspaces/{wid}/diagnostics` evaluates a requested reporting window.
`GET /api/workspaces/{wid}/evaluation-summary` reports measured checks and activity.
`GET /api/workspaces/{wid}/recommendation-history` returns immutable manager
events and after-reporting observations where support exists.

A scenario can specify a `portfolio` with `minimum_spend`, `shared_caps`,
`minimum_roas`, `maximum_cpa` and `packages`. Each package has a key, a map
of campaign IDs to exact amounts, and an optional `exclusive_group`. The
planner validates campaign IDs within the reporting segment. The verifier
checks every accepted allocation after solving.

Analysis accepts `segment`, `days`, and `as_of`. File previews take multipart
field `file`. Confirm an import with a canonical-to-source column map, format,
and defaults. Invalid rows produce a validation response before any active rows
change. Conflicting overlaps return 409. Cross-workspace requests return 404.
