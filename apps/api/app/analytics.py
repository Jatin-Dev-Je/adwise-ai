from __future__ import annotations

from collections import defaultdict
from datetime import date, timedelta
from decimal import Decimal
from hashlib import sha256
import json
from typing import Callable

from .ingestion import MONEY_FIELDS

D = Decimal
ZERO = D("0")
PENNY = D("0.01")
MATURE_ONLY = {"conversions", "purchases", "qualified_leads", "revenue", "purchase_revenue",
               "new_customers", "refunds", "cancellations", "total_revenue", "variable_costs"}


def money(value):
    return float(value.quantize(PENNY))


def total(rows, field) -> Decimal | None:
    if not rows or (field in MATURE_ONLY and any(row["reporting_status"] != "settled" for row in rows)):
        return None
    values = [row["values"].get(field) for row in rows]
    if any(value is None for value in values):
        return None
    return sum((D(value) for value in values), ZERO)


def ratio(n, d):
    return None if n is None or d is None or d <= 0 else n / d


def group_key(row):
    dimensions = tuple((dim,row[dim]) for dim in ("geography", "device", "audience", "placement") if row.get(dim))
    dimension_label = " · ".join(f"{key}: {value}" for key,value in dimensions)
    # A platform boundary is retained even when both export labels happen to agree.
    return (row["currency"], row["platform"], row["level"], row["reporting_timezone"],
            row["attribution_window"], row["conversion_event"], row["metric_family"], dimension_label)


def group_id(key):
    return sha256("\x1e".join(key).encode()).hexdigest()[:20]


def get_groups(rows):
    groups = defaultdict(list)
    for row in rows:
        groups[group_key(row)].append(row)
    return groups


def metrics(rows, margin=None):
    date_range = [min(row["date"] for row in rows), max(row["date"] for row in rows)] if rows else [None, None]
    sources = sorted({row["import_id"] for row in rows})
    fields = set().union(*(row["values"].keys() for row in rows))
    values = {field: total(rows, field) for field in fields}
    family = rows[0]["metric_family"] if rows else "unknown"
    values["outcomes"] = values.get(family)
    values["cvr_clicks"] = values.get("link_clicks")
    values["gross_margin"] = margin
    # Total business metrics and unique reach are not additive across differing entities or days.
    if len(rows) != 1:
        for k in ("total_revenue", "marketing_spend", "reach"):
            values[k] = None
    if not rows or not rows[0]["conversion_event"] or not rows[0]["attribution_window"]:
        for k in ("outcomes", "revenue", "purchase_revenue"):
            values[k] = None
    result = {}

    def emit(key, formula, names, calc: Callable, caveat=None, unit=None):
        inputs = {name: values.get(name) for name in names}
        value = calc(*inputs.values()) if all(v is not None for v in inputs.values()) else None
        result[key] = {
            "value": float(value) if value is not None else None,
            "formula": formula,
            "inputs": {name: str(v) if v is not None else None for name, v in inputs.items()},
            "status": "calculated" if value is not None else "insufficient_data",
            "period": date_range, "source_ids": sources, "unit": unit or "number",
            "caveats": [caveat] if caveat else [],
        }

    for field in ("spend", "revenue", "outcomes", "impressions", "clicks"):
        emit(field, "Sum of eligible source rows", [field], lambda x: x,
             "Requires settled rows with a declared event and attribution window."
             if field in ("revenue", "outcomes") else None,
             "currency" if field in MONEY_FIELDS else "count")
    definitions = {
        "ctr": ("clicks / impressions", "clicks", "impressions", "rate"),
        "cpc": ("spend / clicks", "spend", "clicks", "currency"),
        "cpm": ("1000 × spend / impressions", "spend", "impressions", "currency"),
        "cvr": ("outcomes / link clicks", "outcomes", "cvr_clicks", "rate"),
        "cpa": ("spend / qualifying outcomes", "spend", "outcomes", "currency"),
        "roas": ("attributed revenue / spend", "revenue", "spend", "multiple"),
        "aov": ("purchase revenue / purchases", "purchase_revenue", "purchases", "currency"),
        "cac": ("acquisition spend / new customers", "acquisition_spend", "new_customers", "currency"),
        "frequency": ("impressions / unique reach", "impressions", "reach", "multiple"),
        "mer": ("total business revenue / total marketing spend", "total_revenue", "marketing_spend", "multiple"),
        "return_rate": ("refund count / purchases", "refunds", "purchases", "rate"),
        "cancellation_rate": ("cancellations / purchases", "cancellations", "purchases", "rate"),
    }
    for key, (formula, n, d, unit) in definitions.items():
        emit(key, formula, [n, d], (lambda x, y: ratio(x * 1000, y)) if key == "cpm" else ratio,
             "Scope must supply deduplicated reach." if key == "frequency" else None, unit)
    emit("contribution", "attributed revenue − variable costs − ad spend",
         ["revenue", "variable_costs", "spend"], lambda r, c, s: r - c - s, unit="currency")
    emit("estimated_contribution", "attributed revenue × configured pre-ad margin − ad spend",
         ["revenue", "gross_margin", "spend"], lambda r, m, s: r * m - s,
         "Estimate using the configured pre-ad margin.", "currency")
    emit("break_even_roas", "1 / configured pre-ad contribution margin", ["gross_margin"],
         lambda x: ratio(D(1), x), "Requires a pre-ad contribution margin.", "multiple")
    return result


def summaries(rows, margin):
    campaign_rows = defaultdict(list)
    for row in rows:
        campaign_rows[row["campaign_key"]].append(row)
    output = []
    for key, campaign in campaign_rows.items():
        first = campaign[0]
        sub = defaultdict(list)
        for row in campaign:
            entity = row["ad_id"] or row["ad_set_id"]
            if entity:
                sub[(row["ad_set_id"], entity)].append(row)
        output.append({
            "key": key, "name": first["campaign_name"], "platform": first["platform"],
            "campaign_id": first["campaign_id"], "currency": first["currency"],
            "metrics": metrics(campaign, margin), "row_count": len(campaign),
            "clearance": "approved" if all(row["clearance_status"] == "approved" for row in campaign) else "unverified",
            "evidence_ids": sorted({row["import_id"] for row in campaign}),
            "entities": [{"name": entries[0]["ad_name"] or entries[0]["ad_set_name"] or entity,
                          "ad_set": entries[0]["ad_set_name"], "id": entity,
                          "metrics": metrics(entries, margin)}
                         for (_, entity), entries in sorted(sub.items())],
        })
    return sorted(output, key=lambda item: -(item["metrics"]["spend"]["value"] or 0))


def trends(rows, margin):
    grouped = defaultdict(list)
    for row in rows:
        grouped[row["date"]].append(row)
    result = []
    for day, entries in sorted(grouped.items()):
        computed = metrics(entries, margin)
        result.append({"date": day, **{key: computed[key]["value"]
                       for key in ("spend", "revenue", "outcomes", "cpa", "roas")}})
    return result


def period_changes(rows, margin):
    if not rows:
        return {}
    daily = defaultdict(set)
    for row in rows:
        if row["reporting_status"] == "settled":
            daily[row["date"]].add((row["campaign_key"],row["ad_set_id"],row["ad_id"]))
    if not daily:
        return {}
    largest = max(map(len,daily.values()))
    end = date.fromisoformat(max(day for day,keys in daily.items() if len(keys)==largest))
    output = {}
    for name, days in (("day", 1), ("week", 7), ("month", 30)):
        split = end - timedelta(days=days)
        prior_start = split - timedelta(days=days)
        current = [r for r in rows if split.isoformat() < r["date"] <= end.isoformat()]
        prior = [r for r in rows if prior_start.isoformat() < r["date"] <= split.isoformat()]
        if len({r["date"] for r in current}) != days or len({r["date"] for r in prior}) != days:
            continue
        days_in_comparison = {r["date"] for r in current+prior}
        cohorts = {frozenset(daily[day]) for day in days_in_comparison}
        if len(cohorts) > 1 or any(row["reporting_status"] != "settled" for row in current+prior):
            continue
        current_stats, prior_stats = metrics(current, margin), metrics(prior, margin)
        output[name] = {key: {"current": current_stats[key]["value"], "previous": prior_stats[key]["value"],
                             "change_pct": (current_stats[key]["value"] / prior_stats[key]["value"] - 1) * 100
                             if current_stats[key]["value"] is not None and prior_stats[key]["value"] else None}
                        for key in ("spend", "revenue", "outcomes", "cpa", "roas")}
    return output


def recommendations(campaigns, goals, dataset_version, context="", budget_currency=None):
    from .recommendation_details import detail

    policy = json.dumps(goals.model_dump(mode="json"),sort_keys=True,separators=(",",":"))
    output = []
    for item in campaigns:
        m = item["metrics"]
        order_count = m["outcomes"]["value"]
        cpa, roas = m["cpa"]["value"], m["roas"]["value"]
        low_count = order_count is None or order_count < goals.minimum_conversions
        block = item["key"] in goals.blocked_campaigns or bool(goals.restrictions)
        guardrails = {"return_rate": goals.maximum_return_rate, "cac": goals.maximum_cac}
        failing_guardrails = [field for field, limit in guardrails.items() if limit is not None and
                              (m[field]["value"] is None or D(str(m[field]["value"])) > limit)]
        foreign_currency=budget_currency is not None and item["currency"]!=budget_currency
        verified_zero = (order_count == 0 and goals.target_cpa is not None and goals.target_cpa > 0
                         and D(str(m["spend"]["value"] or 0)) >= goals.target_cpa*3)
        if foreign_currency:
            kind,reasons="review",["The reporting currency differs from the configured business targets."]
        elif verified_zero and not block:
            kind, reasons = "pause", ["At least three target acquisitions were spent with zero settled qualifying outcomes.",
                                      "Confirm conversion tracking and delayed reports before any pause."]
        elif block or low_count or failing_guardrails or (goals.requires_creative_approval and item["clearance"] != "approved"):
            kind = "review"
            reasons = ["Resolve the applicable business restriction, clearance, guardrail or measurement gap."]
            if low_count:
                reasons.append(f"Requires at least {goals.minimum_conversions} confirmed qualifying outcomes.")
            if goals.requires_creative_approval and item["clearance"] != "approved":
                reasons.append("Creative clearance is unverified.")
            if failing_guardrails:
                reasons.append("Unverified or exceeded " + ", ".join(failing_guardrails).replace("_", " ") + ".")
            if block:
                reasons.append("Check the configured campaign restrictions.")
        elif goals.target_cpa is None and goals.target_roas is None:
            kind, reasons = "review", ["Set a target CPA or ROAS to assess budget efficiency."]
        elif (goals.target_cpa is not None and cpa is None) or (goals.target_roas is not None and roas is None):
            kind, reasons = "review", ["Supply settled outcome and revenue fields for the configured targets."]
        elif ((goals.target_cpa is not None and D(str(cpa)) > goals.target_cpa) or
              (goals.target_roas is not None and D(str(roas)) < goals.target_roas)):
            kind, reasons = "reduce", ["Review spend because the historical result misses a configured efficiency target."]
        else:
            kind, reasons = "scale", ["Historical results meet the configured targets. Model a bounded increase."]
        rec_id = sha256(f"{dataset_version}:{context}:{policy}:{item['key']}:{kind}:{m['spend']['period']}".encode()).hexdigest()[:24]
        output.append({"id": rec_id, "kind": kind, "campaign": item["name"], "campaign_key": item["key"],
                       "platform": item["platform"], "reasons": reasons, "evidence_ids": item["evidence_ids"],
                       "assumptions": ["Observational delivery data. Future response has not been established."],
                       "metrics": {k: m[k] for k in ("spend", "outcomes", "cpa", "roas")},
                       "review_required": True, **detail(item,goals if not foreign_currency else goals.model_copy(update={"target_cpa":None,"target_roas":None}),kind,reasons)})
    order = {"pause":0,"reduce":1,"scale":2,"review":3}
    return sorted(output, key=lambda item: (order[item["kind"]], -(item["metrics"]["spend"]["value"] or 0)))
