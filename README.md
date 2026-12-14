# Adwise AI

**Campaign decisions backed by reporting evidence.**

Adwise AI is a local workspace for performance marketers and agencies. Bring a
campaign export, check which reports support a decision, and build a budget
scenario that respects your targets and spending limits.

[Watch the demo](#product-demo) · [Quick start](#quick-start) · [Try the demo](#try-the-demo) ·
[Architecture](docs/ARCHITECTURE.md) · [Current release](IMPLEMENTATION_STATUS.md)

## Product demo

**Where should the next ₹1 lakh go?** Follow a drop in return on ad spend
through the analyst, campaign review, and two budget scenarios in the
synthetic Nila & Co. workspace.

[![Animated preview of the Adwise AI budget walkthrough. Select to download the full 50-second video.](docs/images/adwise-preview.gif)](https://github.com/Jatin-Dev-Je/adwise-ai/releases/download/product-demo/Adwise-AI-Demo-1080p.mp4)

[**Full HD video** · 50 seconds · 26 MB](https://github.com/Jatin-Dev-Je/adwise-ai/releases/download/product-demo/Adwise-AI-Demo-1080p.mp4) ·
[720p video · 7 MB](https://github.com/Jatin-Dev-Je/adwise-ai/raw/refs/heads/main/apps/web/public/demo/adwise-720p.mp4) ·
[Text walkthrough](apps/web/public/demo/walkthrough.txt)

After [local setup](#quick-start), select **Watch demo** on the
[product home](http://127.0.0.1:3000/welcome) or workspace overview to play
the video offline.

## What you can do

| Workflow | What Adwise provides |
| --- | --- |
| Audit performance | Import CSV or XLSX, review column mappings, and inspect CPA, ROAS, and outcome calculations down to the source report. |
| Investigate changes | Ask about a change over a reporting period, inspect each campaign's contribution, and carry that context into a follow-up. |
| Plan spend | Compare incremental budget and reallocation scenarios with campaign limits, shared caps, portfolio guardrails, and published assumptions. |
| Review recommendations | Record manager decisions, adjustments, and implementation dates. Compare subsequent reporting once the evidence settles. |
| Inspect creative evidence | Review media locations and exact copy excerpts, and estimate sample size, budget, and reporting time for an experiment. |

Compatible reporting segments, financial checks, and evidence validation run
in code. Model-assisted tool selection is optional. Recommendations, budgets,
and manager actions are recorded locally for review.

## Quick start

**Requirements:** Python 3.11+ and Node.js 22. The Windows starter installs
the locked dependencies on the first run.

```powershell
git clone https://github.com/Jatin-Dev-Je/adwise-ai.git
Set-Location adwise-ai
.\scripts\start.ps1
```

Open the [Adwise workspace](http://127.0.0.1:3000) or visit the
[product home](http://127.0.0.1:3000/welcome). The local
[API reference](http://127.0.0.1:8000/docs) is available while the backend runs.
SQLite stores workspace data under `runtime/`.

## Try the demo

Open the built-in **Nila & Co.** workspace for 90 days of synthetic Meta and
Google campaign records. The demo runs in offline analysis mode without a key.

1. Open **Overview** and select a recommendation to inspect its supporting evidence.
2. Ask **AI analyst** how ROAS changed over the last 14 days, then ask which campaign contributed most to the change.
3. Open **Budget planner**, change a spending limit, and compare the projected allocation and unallocated cash.
4. For your own data, choose **New workspace**, set your targets and budget, and upload a report from **Data sources**. The same page offers a CSV template and a downloadable demo export.

[Product home preview](docs/images/product-home.png) ·
[Overview preview](docs/images/overview.png) ·
[Budget planner preview](docs/images/budget.png) ·
[Analyst preview](docs/images/analyst.png)

## Architecture

- **Web** uses Next.js and React for workspaces, reporting, and review.
- **API and storage** use FastAPI, SQLAlchemy, SQLite, and Alembic.
- **Decisions** use deterministic metric calculations, a SciPy mixed-integer solver for coupled constraints, and an independent allocation verifier.
- **Analyst** uses bounded evidence tools. OpenAI Responses and loopback Ollama adapters can be enabled through [provider configuration](docs/AI_AGENT_DESIGN.md#enable-an-external-model-deliberately). Provider integration has been tested with mocks.

## Verify locally

With the application running for the browser journeys:

```powershell
.\.venv\Scripts\python.exe -B -m pytest -q
Push-Location apps/web
npm.cmd run test:e2e
npm.cmd run build
Pop-Location
```

The Playwright suite uses Microsoft Edge on Windows. The current validation
includes 21 backend tests, six browser journeys, and a Next.js production
build. The API tests cover six synthetic businesses and one held-out fixture.

## Release scope

Adwise AI is a working local MVP. Scenario forecasts use bounded historical
efficiency. Managed sign-in, hosted deployment, cross-platform conversion
deduplication, and live provider quality measurements remain on the roadmap.

[API documentation](docs/API_DOCUMENTATION.md) · [Evaluation](docs/EVALUATION.md) ·
[Security](docs/SECURITY.md) · [Deployment](docs/DEPLOYMENT.md) ·
[Implementation status](IMPLEMENTATION_STATUS.md)
