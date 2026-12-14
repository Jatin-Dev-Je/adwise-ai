# Implementation status

## Recoverable checkpoint

The development machine retains a source and SQLite checkpoint in its local
`runtime/checkpoints/` directory. The checkpoint manifest verifies both files.
Original HackerRank candidate archive and output hashes still match.

## Implemented

- Audited all previously implemented routes in Edge. Existing import, campaign,
  report, creative and onboarding flows remain available.
- Analyst with strict next-step routing, ten-plus evidence tools, scoped
  conversation follow-ups, deterministic answers and visible provider mode.
- Server-only OpenAI Responses and loopback Ollama adapters, explicit workspace
  consent, metering, bounded retries, a validated step cache, cost reservations,
  and safe offline fallback. Real provider connectivity has not been exercised.
- Compatible period diagnostics, arithmetic ROAS and funnel decomposition,
  contribution and spend signals, missing or late reporting, and creative
  delivery signals with explicit causal limits.
- Decision-ready scale, reduce, pause and review recommendations with observed
  support, distance to a configured target, evidence, risks and success criteria.
- A joint minor-unit solver for campaign minimums, shared limits, portfolio CPA
  and ROAS, fixed packages, exclusive alternatives, and minimum outcome volume.
  The workspace independently rechecks the allocation and shows sensitivity.
- Same-window budget reallocation from an explicit source to an eligible
  recipient. Report the untransferred portion and hold total workspace spend constant.
- Append-only recommendation review, manager-adjusted amounts, decision
  rationale, separately recorded implementation, and before/after reporting.
- Internal evaluation panel for executed checks, coverage gaps, model and cost
  activity, and manager decisions.

## Verified

- 21 backend tests passed. Six independent business datasets and one held-out
  business exercise onboarding, ingestion, decisions, planning and export.
- Mocked adapters and a concurrent reservation test exercised cost and
  semantic guardrails without sending data to a provider.
- All four Alembic revisions applied to a clean SQLite database with no
  detected schema drift.
- 5 Edge end-to-end journeys passed, including the product landing and demo handoff, investigation follow-ups,
  source upload and mapping, budget changes, manager review, creative inspection,
  report export, and mobile layout.
- The Next.js production build and TypeScript checks passed.
- Captured the product landing and workspace routes in `runtime/screenshots/`, including the mobile overview.

## Remaining limitations

- Forecasts are range scenarios using bounded historical efficiency, with no
  learned response curve or demonstrated causal effect.
- Cross-platform outcome deduplication, arbitrary free-text policy extraction,
  multimodal semantic approval, and production semantic accuracy labels are
  pending. The current app holds incompatible reporting segments apart.
- Fixed package definition is available in the scenario API. The browser
  planner manages portfolio floors, ceilings, and conditional campaign
  minimums. Recommendation history is observational.
- No managed sign-in, team membership, PostgreSQL RLS or hosted storage has
  been introduced. No external provider calls, deployment or ad-account
  write operations were performed.

[Decision audit](docs/DECISION_UPGRADE.md) · [Provider design and startup](docs/AI_AGENT_DESIGN.md) · [Local setup](README.md)
