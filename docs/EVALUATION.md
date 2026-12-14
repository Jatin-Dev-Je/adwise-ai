# Evaluation

Workspace evaluation distinguishes a measured property from a coverage gap.
The planner independently checks the cash balance, eligible entities, currency,
campaign and shared ceilings, forecast arithmetic, scoped targets, required
approval, package legs and exclusivity. It recomputes portfolio CPA/ROAS and
minimum spend from the selected allocations. Solver optimality across
arbitrary future rules and actual forecast accuracy remain unverified.

Analyst tests use mocked provider transport and test databases. They cover
question-to-tool routing, source ownership, fabricated campaign IDs,
semantic retries, accepting and reusing cached steps, keeping a zero budget
from calling a provider, and recording usage. Operational counters distinguish
tool contribution from actual correctness or measured business impact.
A separate held-out business fixture is not read by application logic.

Six independent synthetic industries cover distinct events, attribution
periods, currencies, reporting delays, missing revenue, signed revenue
adjustments, declines, and mandatory policy restrictions. Their integration
tests exercise workspace creation, CSV import, analysis, compatible
recommendations, planning, offline analysis and export. Tests use a separate
database and do not send workspace data externally.

The dashboard shows executed checks, current coverage gaps, recent measured
investigation statistics, manager dispositions and a link to observational
outcomes. Production semantic extraction accuracy and unsupported-claim recall
require annotated assessments and are shown as insufficient coverage.
