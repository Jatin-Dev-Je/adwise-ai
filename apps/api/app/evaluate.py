from __future__ import annotations

from collections import Counter
from math import isclose
from decimal import Decimal as D, ROUND_DOWN

OK = "verified_correct"
BAD = "verified_violation"
UNKNOWN = "insufficient_coverage"
NA = "not_applicable"


def finding(executed, result, detail):
    return {"executed": executed, "status": result, "detail": detail}


def evaluate_plan(plan, campaigns, goals, input_budget, scenario=None):
    allocations = plan["allocations"]
    by_key = {row["key"]: row for row in campaigns}
    amounts = [D(row["amount"]) for row in allocations]
    budget = D(input_budget)
    spent = sum(amounts, D(0))
    conserved = all(x > 0 for x in amounts) and spent + D(plan["unallocated"]) == budget and 0 <= spent <= budget
    within_remaining = (goals.remaining_budget is not None and spent <= goals.remaining_budget) or spent == 0
    keys = Counter(row["key"] for row in allocations)
    eligible = all(key in by_key and key not in goals.blocked_campaigns and count == 1 for key, count in keys.items())
    observed_currency = all(key in by_key and by_key[key]["currency"] == plan["currency"] for key in keys)
    exact_support = all(key in by_key and set(row["evidence_ids"]) == set(by_key[key]["evidence_ids"])
                        and bool(row["evidence_ids"]) for row in allocations for key in [row["key"]])
    clearance = all(key in by_key and by_key[key]["clearance"] == "approved" for key in keys)
    channel = Counter()
    caps = True
    target_ok = True
    forecast_ok = True
    if scenario is not None:
        configured_increase = scenario.max_increase_pct
        increase = min(goals.maximum_increase_pct, configured_increase if configured_increase is not None else 100)
        target_cpa = min((x for x in (goals.target_cpa, scenario.target_cpa) if x is not None),default=None)
        target_roas = max((x for x in (goals.target_roas, scenario.target_roas) if x is not None),default=None)
        budget_after_reserve = min(budget, goals.remaining_budget if goals.remaining_budget is not None else D(0)) - scenario.experiment_reserve
        within_remaining = within_remaining and (not allocations or spent <= budget_after_reserve)
        discount = {"conservative":D(".72"),"balanced":D(".82"),"growth":D(".9"),"custom":D(".82")}[scenario.preset]
    else:
        increase = goals.maximum_increase_pct
    order_sum = D(0)
    portfolio_rev=D(0)
    unknown_projection=False
    quantum = D(1) if plan["currency"] in {"JPY","KRW","VND"} else D(".01")
    for row in allocations:
        item = by_key.get(row["key"])
        if item is None:
            caps = False
            continue
        baseline = item["metrics"]["spend"]["inputs"]["spend"]
        if baseline is None or D(row["amount"]) > min(
            (D(baseline) * increase / 100).quantize(quantum,rounding=ROUND_DOWN),
            goals.campaign_caps.get(row["key"], budget)
        ):
            caps = False
        channel[item["platform"]] += D(row["amount"])
        if scenario is None:
            continue
        values = item["metrics"]
        outcome_count = values["outcomes"]["inputs"]["outcomes"]
        spend = D(baseline) if baseline is not None else D(0)
        outs = D(outcome_count) if outcome_count is not None else D(0)
        if spend <= 0 or outs < goals.minimum_conversions:
            target_ok = forecast_ok = False
            continue
        efficiency = outs * discount / spend
        estimate = D(row["amount"]) * efficiency
        order_sum += estimate
        forecast_ok = forecast_ok and isclose(row["expected_orders"], round(float(estimate),2),abs_tol=.00001)
        if target_cpa is not None and (not efficiency or D(1)/efficiency > target_cpa):
            target_ok = False
        attrib = values["revenue"]["inputs"]["revenue"]
        projected_roas = D(attrib)*discount/spend if attrib is not None else None
        if projected_roas is None:
            unknown_projection=True
        else:
            portfolio_rev+=D(row["amount"])*projected_roas
        if target_roas is not None and (projected_roas is None or projected_roas < target_roas):
            target_ok = False
        for key, ceiling, n, d in (("return_rate",goals.maximum_return_rate,"refunds","purchases"),
                                   ("cac",goals.maximum_cac,"acquisition_spend","new_customers")):
            inputs = values[key]["inputs"]
            if ceiling is not None and (inputs[n] is None or inputs[d] is None or
                                        D(inputs[d]) <= 0 or D(inputs[n])/D(inputs[d]) > ceiling):
                target_ok = False
    if scenario is not None and allocations and order_sum < scenario.minimum_orders:
        target_ok = False
    if goals.restrictions and allocations:
        target_ok = False
    caps = caps and all(amount <= goals.channel_caps.get(platform, budget) for platform, amount in channel.items())
    portfolio=scenario.portfolio if scenario is not None else None
    portfolio_ok=True
    if portfolio is not None:
        from collections import defaultdict
        by_amount={entry["key"]:D(entry["amount"]) for entry in allocations}
        packages={package.key:package for package in portfolio.packages}
        selected=plan.get("selected_packages",[])
        if len(set(selected))!=len(selected) or any(key not in packages for key in selected):
            portfolio_ok=False
        else:
            exclusive=Counter()
            actual_legs=defaultdict(lambda:D(0))
            for key in selected:
                package=packages[key]
                if package.exclusive_group:
                    exclusive[package.exclusive_group]+=1
                for campaign,amount in package.legs.items():
                    actual_legs[campaign]+=amount
            portfolio_ok=all(count<=1 for count in exclusive.values())
            fixed_campaigns={key for package in portfolio.packages for key in package.legs}
            portfolio_ok=portfolio_ok and all(by_amount.get(key,D(0))==actual_legs[key] for key in fixed_campaigns)
        portfolio_ok=portfolio_ok and all(
            sum(by_amount.get(key,D(0)) for key in set(limit.campaigns))<=limit.limit for limit in portfolio.shared_caps)
        portfolio_ok=portfolio_ok and all(not by_amount.get(key) or by_amount[key]>=limit
                                          for key,limit in portfolio.minimum_spend.items())
        if spent and portfolio.minimum_roas is not None:
            portfolio_ok=portfolio_ok and not unknown_projection and portfolio_rev>=portfolio.minimum_roas*spent
        if spent and portfolio.maximum_cpa is not None:
            portfolio_ok=portfolio_ok and spent<=portfolio.maximum_cpa*order_sum
    return {
        "portfolio_rules":finding(portfolio is not None,(OK if portfolio_ok else BAD) if portfolio is not None else NA,
              "Recomputed shared caps, package legs and exclusivity, minimum spend and pooled efficiency."),
        "budget": finding(True, OK if conserved and within_remaining else BAD, "Recomputed spend, cash balance and workspace ceiling."),
        "eligibility": finding(bool(keys), OK if eligible and keys else BAD if keys else NA, "Checked campaign membership and uniqueness."),
        "currency": finding(bool(keys), OK if observed_currency and keys else BAD if keys else NA, "Verified currencies from underlying campaigns."),
        "shared_caps": finding(bool(keys), OK if caps and keys else BAD if keys else NA, "Recomputed campaign and channel limits."),
        "creative_clearance": finding(bool(goals.requires_creative_approval and keys),
            (OK if clearance else BAD) if goals.requires_creative_approval and keys else NA,
            "Checked the recorded approval status for funded campaigns."),
        "business_targets": finding(bool(scenario and keys), (OK if target_ok else BAD) if scenario and keys else NA,
                                    "Recomputed CPA, ROAS, other configured guardrails and minimum volume."),
        "forecast_arithmetic": finding(bool(scenario and keys), (OK if forecast_ok else BAD) if scenario and keys else NA,
                                        "Recomputed estimated outcomes from declared scenario assumptions."),
        "evidence_linkage": finding(bool(keys), (OK if exact_support else BAD) if keys else NA, "Compared allocation references with scoped imports."),
        "optimality": finding(False, UNKNOWN, "No independent oracle for the objective across all customer constraints."),
        "forecast_accuracy": finding(False, UNKNOWN, "A historical backtest or prospective evidence is required."),
    }


def evaluate_scope(rows, cutoff, metrics):
    compatibility = ("currency","platform","level","reporting_timezone","attribution_window",
                     "conversion_event","metric_family","geography","device","audience","placement")
    metric = metrics["spend"]
    references = [row["row_key"] for row in rows]
    time_valid = all(row["date"] <= cutoff and row["available_on"] <= cutoff for row in rows)
    compatible = bool(rows) and all(all(row.get(key)==rows[0].get(key) for key in compatibility) for row in rows)
    observed = [row["values"].get("spend") for row in rows]
    spend_valid = (all(v is not None for v in observed) and
                   metric["inputs"]["spend"] == str(sum((D(v) for v in observed), D(0)))) if rows else False
    settled = rows and all(row["reporting_status"]=="settled" for row in rows)
    declared = rows and all(rows[0].get(k) for k in ("conversion_event","attribution_window"))
    observations = [row["values"].get(row["metric_family"]) for row in rows]
    if settled and declared and all(value is not None for value in observations):
        expected = sum((D(value) for value in observations),D(0))
        supplied = metrics["outcomes"]["value"]
        counts = finding(True, OK if supplied is not None and isclose(supplied,float(expected)) else BAD,
                         "Recomputed qualifying outcomes from settled compatible source rows.")
    elif rows:
        counts = finding(True, OK if metrics["outcomes"]["value"] is None else BAD,
                         "Verified unknown status for incomplete or undefined outcomes.")
    else:
        counts = finding(False, NA, "No visible performance evidence.")
    return {"outcome_arithmetic":counts,"temporal_cutoff": finding(bool(rows), (OK if time_valid else BAD) if rows else NA, "Checked delivery and publication dates."),
            "attribution": finding(bool(rows), (OK if compatible else BAD) if rows else NA, "Checked compatibility partition."),
            "unique_rows": finding(bool(rows), (OK if len(references)==len(set(references)) else BAD) if rows else NA,
                                   "Checked duplicate reporting keys."),
            "spend_arithmetic": finding(bool(rows), (OK if spend_valid else BAD) if rows else NA, "Independently added reported spend."),
            "causal_entailment": finding(False, UNKNOWN, "An observational import cannot establish cause.")}
