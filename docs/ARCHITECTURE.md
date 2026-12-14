# Architecture

```mermaid
flowchart LR
    Browser[Next.js App Router workspace] -->|Same-origin API| Service[FastAPI]
    Service --> Identity[Browser session and workspace check]
    Identity --> Intake[Import preview and versioned commit]
    Intake --> Store[(SQLite or migrated PostgreSQL)]
    Identity --> Analysis[Temporal selection and compatible segments]
    Store --> Analysis
    Analysis --> Metrics[Deterministic metrics and evidence]
    Metrics --> Planner[Bounded incremental budget and recommendations]
    Planner --> Review[Independent verdicts]
    Metrics --> Analyst[Structured tool orchestrator]
    Analyst --> Choice[Offline routing or consent-gated OpenAI / Ollama]
    Analyst --> Audit[Workspace reservations, cache and tool trace]
    Planner --> History[Manager decisions and observational follow-up]
    Identity --> Media[Observable image, copy and MP4 inspection]
    Media --> Store
```

## Repository audit

| Historical area | Verified finding | Decision for Adwise |
| --- | --- | --- |
| `evidence.py`, `policy.py` | Eight file-backed SQLite sources and case IDs shape the search path. Report publication and measurement definitions are useful controls. | Retain cutoff and provenance concepts. Build a new customer import contract and workspace-scoped storage. |
| `semantic_spec.py`, `agent.py`, `semantic_inference.py` | Typed evidence and validation exist. The old packet assumes challenge facts and consumers sometimes reject model deltas. | Keep execution behind validated contracts. Providers default to off, and OpenAI requires explicit consent and a workspace reservation. |
| `local_rules.py`, `decision_review.py` | Regexes encode signed note formats and domain-specific rollout language. | Hosted customer instructions need independent extraction validation. Offline product holds written restrictions for review. |
| `numerical_engine.py` | Decimal financial checks are reusable patterns. Forecasts and exact booking menus depend on challenge records. Exact enumeration has a 16-option limit. | Use a separable incremental path and a verified mixed-integer path for coupled constraints, both with explicit response assumptions. |
| `creative_review.py`, `media_evidence.py` | Review rules and bundled asset observations use dataset-specific assets. Asset hashing and precise locations are generalizable. | Use fresh asset inspection, private workspace access and explicit approval requirements. |
| `comparisons.py`, `follow_up.py` | The comparison logic relies on the historical experiment schema and signed test terms. | Use a new power and feasibility calculator that states its design assumptions. |
| `production.py`, `experiment_budget.py` | Batch replay and atomic local budget patterns were useful. Local paths, fixed pilot costs, and case IDs are challenge-specific. | Record versioned tool steps and atomic per-workspace model metering separately from the historical benchmark. |
| `evaluation/`, tests | Separate checks caught injected faults. Some oracles match specific statements and the historical run left 377 coverage gaps. | Rebuild evaluators with independently constructed customer fixtures and explicit execution and coverage states. |

No original data files, media, submission packages, cached responses, labels or
transcripts were copied into this repository. The numerical, validation and
audit patterns were reimplemented against new contracts.
