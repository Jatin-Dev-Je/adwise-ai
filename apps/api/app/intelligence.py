from __future__ import annotations

from decimal import Decimal
from math import ceil, sqrt
from statistics import NormalDist
from typing import Annotated

from pydantic import Field

from .contracts import Closed, Money


class ExperimentInput(Closed):
    question: Annotated[str, Field(min_length=3, max_length=300)]
    change: Annotated[str, Field(min_length=2, max_length=160)]
    baseline: Annotated[Decimal, Field(gt=0, lt=1)] | None = None
    minimum_effect: Annotated[Decimal, Field(gt=0, lt=1)] = Decimal(".02")
    unit_cost: Money | None = None
    daily_capacity: Annotated[int, Field(ge=1, le=1_000_000)] | None = None
    reporting_days: Annotated[int, Field(ge=0, le=90)] = 3
    available_days: Annotated[int, Field(ge=1, le=365)] | None = None
    budget: Money | None = None


def design_experiment(inputs, goals):
    baseline = float(inputs.baseline) if inputs.baseline is not None else None
    mde = float(inputs.minimum_effect)
    n = None
    if baseline is not None and baseline + mde < 1:
        target = baseline + mde
        mid = (target + baseline) / 2
        z95, z80 = NormalDist().inv_cdf(.975), NormalDist().inv_cdf(.8)
        n = ceil(((z95 * sqrt(2 * mid * (1-mid)) +
                  z80 * sqrt(baseline * (1-baseline) + target * (1-target))) / mde) ** 2)
    days = ceil(2 * n / inputs.daily_capacity) + inputs.reporting_days if n is not None and inputs.daily_capacity else None
    price = inputs.unit_cost * n * 2 if n is not None and inputs.unit_cost is not None else None
    budget = min((v for v in (goals.remaining_budget, inputs.budget) if v is not None), default=None)
    affordability = price <= budget if price is not None and budget is not None else None
    timely = days <= inputs.available_days if days is not None and inputs.available_days is not None else None
    feasibility = "infeasible" if False in (affordability,timely) else "feasible" if affordability is True and timely is True else "review"
    return {"status": feasibility, "question": inputs.question, "hypothesis": "Changing "+inputs.change+" improves the qualifying conversion rate.",
            "control": "Current approved version", "variant": "Change only "+inputs.change,
            "held_fixed": ["Audience assignment criteria","Offer","Placement","Spend policy","Attribution window"],
            "primary": "Settled qualifying conversions per randomized eligible participant",
            "secondary": ["Workspace CPA, return rate and creative requirements apply where configured"],
            "sample_per_arm": n, "minimum_effect": mde, "baseline": baseline, "budget": str(price) if price is not None else None,
            "duration_days": days, "reporting_days": inputs.reporting_days, "fits_budget": affordability, "fits_deadline": timely,
            "success": "Both arms settle, the two-sided 95% interval excludes zero, the point estimate meets the MDE, and guardrails pass.",
            "stopping": "Stop at the pre-set sample horizon. Pause earlier for a documented safety breach or invalid assignment.",
            "assumptions": ["Equal random assignment to independent arms", "Two-sided 5% significance, 80% power", "Daily capacity is shared across both arms", "Approval and actual future outcomes remain unverified"]}
