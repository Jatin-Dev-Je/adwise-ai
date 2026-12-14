from __future__ import annotations

from decimal import ROUND_DOWN

from .analytics import D, PENNY, ZERO, money

DISCOUNTS = {"conservative": D(".72"), "balanced": D(".82"), "growth": D(".9"), "custom": D(".82")}


def metric_ratio(item, metric, numerator, denominator):
    inputs = item["metrics"][metric]["inputs"]
    n, d = inputs[numerator], inputs[denominator]
    return D(n) / D(d) if n is not None and d is not None and D(d) > 0 else None


def plan_budget(campaigns, profile, goals, scenario):
    budget = scenario.budget
    cap_pct = min(scenario.max_increase_pct if scenario.max_increase_pct is not None else goals.maximum_increase_pct,
                  goals.maximum_increase_pct)
    margin = scenario.contribution_margin if scenario.contribution_margin is not None else goals.gross_margin
    discount = DISCOUNTS[scenario.preset]
    quantum = D(1) if profile.currency in {"JPY","KRW","VND"} else PENNY
    max_cpa = min(filter(lambda x: x is not None, (scenario.target_cpa, goals.target_cpa)), default=None)
    min_roas = max(filter(lambda x: x is not None, (scenario.target_roas, goals.target_roas)), default=None)
    usable = min(budget, goals.remaining_budget if goals.remaining_budget is not None else budget) - scenario.experiment_reserve
    diagnostics = []
    if usable < 0:
        diagnostics.append("Experiment reserve exceeds available budget.")
    if goals.remaining_budget is None:
        diagnostics.append("Set a verified remaining budget in Business settings.")
    if scenario.experiment_reserve > 0:
        diagnostics.append("The experiment reserve is held as cash and does not book a test.")
    if max_cpa is None and min_roas is None:
        diagnostics.append("Set a target CPA or target ROAS before allocating more budget.")
    if goals.restrictions:
        diagnostics.append("Review the written restrictions and encode them before allocating funds.")
    blocked_globally = usable < 0 or goals.remaining_budget is None or (max_cpa is None and min_roas is None) or bool(goals.restrictions)
    eligible, excluded = [], []
    for item in campaigns:
        m = item["metrics"]
        spend_input = m["spend"]["inputs"]["spend"]
        outcome_input = m["outcomes"]["inputs"]["outcomes"]
        spend = D(spend_input) if spend_input is not None else ZERO
        orders = D(outcome_input) if outcome_input is not None else None
        roas = metric_ratio(item, "roas", "revenue", "spend")
        reasons = []
        if item["currency"] != profile.currency:
            reasons.append("Campaign currency differs from the workspace budget.")
        if goals.requires_creative_approval and item["clearance"] != "approved":
            reasons.append("Creative approval is unverified.")
        if item["key"] in goals.blocked_campaigns:
            reasons.append("Campaign is blocked by workspace policy.")
        if orders is None or orders < goals.minimum_conversions or not spend:
            reasons.append("Insufficient settled orders and spend.")
        if goals.maximum_return_rate is not None:
            rate = metric_ratio(item, "return_rate", "refunds", "purchases")
            if rate is None or rate > goals.maximum_return_rate:
                reasons.append("Return-rate guardrail is unknown or exceeded.")
        if goals.maximum_cac is not None:
            cac = metric_ratio(item, "cac", "acquisition_spend", "new_customers")
            if cac is None or cac > goals.maximum_cac:
                reasons.append("CAC guardrail is unknown or exceeded.")
        efficiency = orders / spend * discount if orders is not None and spend else ZERO
        forecast_roas = roas * discount if roas is not None else None
        if max_cpa is not None and (efficiency <= 0 or D(1) / efficiency > max_cpa):
            reasons.append("Scenario CPA exceeds the target or cannot be calculated.")
        if min_roas is not None and (forecast_roas is None or forecast_roas < min_roas):
            reasons.append("Scenario ROAS falls below the target or cannot be calculated.")
        score = efficiency
        if profile.objective == "revenue":
            score = forecast_roas if forecast_roas is not None else ZERO
        if profile.objective == "contribution":
            score = forecast_roas * margin - 1 if forecast_roas is not None and margin is not None else ZERO
        increase_cap = (spend * cap_pct / 100).quantize(quantum,rounding=ROUND_DOWN)
        campaign_cap = goals.campaign_caps.get(item["key"])
        cap = min(increase_cap,campaign_cap) if campaign_cap is not None else increase_cap
        cap_reasons = []
        if cap == increase_cap:
            cap_reasons.append("Campaign increase limit")
        if campaign_cap is not None and cap == campaign_cap:
            cap_reasons.append("Configured campaign ceiling")
        if cap <= 0 or score <= 0:
            reasons.append("No positive incremental capacity under this scenario and objective.")
        if blocked_globally:
            reasons.append("An applicable portfolio requirement is unresolved.")
        if reasons:
            excluded.append({"key": item["key"], "name": item["name"], "reasons": reasons})
        else:
            eligible.append((score, cap, efficiency, forecast_roas, item, cap_reasons))

    allocations = []
    remaining = max(usable, ZERO)
    joint = None
    selected_packages=[]
    if (scenario.portfolio or scenario.minimum_orders) and not blocked_globally:
        from .coupled import solve
        joint,selected_packages,problem=solve(eligible,goals,scenario,remaining,quantum)
        if problem:
            diagnostics.append(problem)
    channel_used = {}
    for _, cap, efficiency, projected_roas, item, cap_reasons in sorted(eligible, key=lambda row: (-row[0], row[4]["key"])):
        channel = item["platform"]
        channel_cap = goals.channel_caps.get(channel)
        channel_remaining = channel_cap - channel_used.get(channel,ZERO) if channel_cap is not None else None
        if joint is not None:
            take=joint.get(item["key"],ZERO)
        else:
            take=min(cap,remaining,channel_remaining) if channel_remaining is not None else min(cap,remaining)
        if take <= 0:
            excluded.append({"key": item["key"], "name": item["name"],
                             "reasons": ["The joint objective or a portfolio requirement excluded this option."
                                         if joint is not None else "Higher-ranked eligible campaigns consume the usable budget or channel cap."]})
            continue
        remaining -= take
        binding = list(cap_reasons) if take == cap else []
        if channel_remaining is not None and take == channel_remaining:
            binding.append("Channel ceiling")
        if remaining == 0:
            binding.append("Usable budget exhausted")
        if scenario.portfolio and joint is not None:
            for cap_rule in scenario.portfolio.shared_caps:
                if item["key"] in cap_rule.campaigns and sum(joint.get(key,ZERO) for key in set(cap_rule.campaigns))==cap_rule.limit:
                    binding.append("Shared cap: "+cap_rule.name)
            for package in scenario.portfolio.packages:
                if package.key in selected_packages and item["key"] in package.legs:
                    binding.append("Fixed package: "+package.key)
            if take==scenario.portfolio.minimum_spend.get(item["key"]):
                binding.append("Campaign minimum")
        channel_used[channel] = channel_used.get(channel, ZERO) + take
        revenue = take * projected_roas if projected_roas is not None else None
        allocations.append({
            "key": item["key"], "name": item["name"], "platform": channel,
            "amount": str(take), "expected_orders": round(float(take * efficiency), 2),
            "_orders": str(take * efficiency),
            "expected_cpa": money(D(1) / efficiency) if efficiency else None,
            "expected_revenue": money(revenue) if revenue is not None else None,
            "expected_contribution": money(revenue * margin - take) if revenue is not None and margin is not None else None,
            "historical_spend": item["metrics"]["spend"]["value"], "cap": str(cap),
            "binding": binding,
            "evidence_ids": item["evidence_ids"],
        })
    expected_orders = sum((D(item.pop("_orders")) for item in allocations), ZERO)
    if expected_orders < scenario.minimum_orders:
        diagnostics.append("This scenario does not reach the requested minimum order count within the selected constraints.")
        allocations = []
        selected_packages = []
        expected_orders = ZERO
    spent = sum((D(item["amount"]) for item in allocations), ZERO)
    total_revenues = [item["expected_revenue"] for item in allocations]
    total_profit = [item["expected_contribution"] for item in allocations]
    return {
        "funded": str(spent), "unallocated": str(budget - spent), "budget": str(budget),
        "status": "feasible" if allocations else "hold",
        "allocations": allocations, "excluded": excluded, "diagnostics": diagnostics,
        "expected_orders": round(float(expected_orders), 2),
        "expected_revenue": round(sum(total_revenues), 2) if allocations and all(x is not None for x in total_revenues) else None,
        "contribution": round(sum(total_profit), 2) if allocations and all(x is not None for x in total_profit) else None,
        "discount": float(discount), "scenario": scenario.preset, "currency": profile.currency,
        "solver": "mixed_integer" if joint is not None else "separable",
        "selected_packages": selected_packages,
        "sensitivity":{"expected_outcomes_low":round(float(expected_orders*max(ZERO,discount-D(".1"))/discount),2),
                       "expected_outcomes_high":round(float(expected_orders*min(D(1),discount+D(".1"))/discount),2),
                       "assumption":"A ten percentage point change in the assumed efficiency factor with spend held fixed."},
        "assumptions": [f"Uses {int(discount * 100)}% of recent historical efficiency.",
                        "Allocates incremental budget over a window comparable to the selected evidence.",
                        "Linear response within a bounded spend increase is a scenario assumption.",
                        "Actual delivery, revenue and outcomes may differ."],
        "review_required": True,
    }
