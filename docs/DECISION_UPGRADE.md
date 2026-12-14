# Decision workspace upgrade

## Baseline audit

The pre-upgrade application was inspected in Edge across the landing screen,
overview, campaign list and drill-down, recommendations, budget, creative,
experiments, analyst, reports, sources, settings, evaluation, and onboarding.
No baseline JavaScript exceptions or desktop overflow were observed on this
pass. The selected mobile pages stayed within 390 pixels.

The dashboard and existing imports already used underlying data. The most
material shortcomings were in decision support.

| Finding | Change |
| --- | --- |
| The analyst matched a few regular expressions and could not carry an investigation across questions. | A bounded provider-selected tool loop shares deterministic tools with an identifiable offline route. Follow-ups keep the period, scope, cutoff, and selected campaign. |
| A greedy revenue objective could miss a feasible minimum-order allocation. | A separate mixed-integer path handles joint constraints and minimum volume, with a Decimal verifier. |
| Recommendation tiles described a generic scale or reduce action, and links did not select the referenced card. | Action, observed exposure, confidence basis, evidence, risks and success criteria are visible. Dashboard links now point to the specific campaign recommendation. |
| Review actions overwrote a single state and could not reconcile future evidence. | The workspace maintains append-only decision events, an immutable recommendation snapshot and an observational follow-up. |
| Signed revenue adjustments were rejected and budget goals could be applied to a different currency in recommendation views. | Signed revenue fields accept adjustments. Currency-mismatched goals cause review. |
| A single aggregate view could hide missing reports and suggest causality. | The diagnostics preserve compatible settled cohorts, decompose ROAS arithmetic, and expose reporting and causal limitations. |

## Checkpoint

The checkpoint is in `runtime/checkpoints/20261213T143626Z`. It contains a
source archive, a consistent SQLite backup and a SHA-256 manifest. The
checkpoint has no environment secrets, virtual environments or dependency
directories. Keep the database copy local. For a recovery drill, expand
the source archive into a fresh folder, place the verified copy at
`runtime/adwise.sqlite3`, install locked dependencies and launch there.
This leaves the current workspace and its database available.

## Decision limits

Budget projections use bounded historical efficiency and a visible
sensitivity range. They do not establish a causal response curve.
Portfolio optimization operates on a compatible reporting segment; cross-platform
attributed outcomes can overlap. Packages use the amounts entered or sent in
the scenario contract. The tool does not book or deploy them.

The workbench can propose a controlled experiment, analyse creative delivery
and show price or CTA evidence. It has no visual semantic approval oracle.
The acceptance panel reports only activity and checks it can measure.
