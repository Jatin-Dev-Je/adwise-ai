"""Decision evidence and observational follow-up for manager reviews."""
from datetime import date,timedelta
from decimal import Decimal as D

from .analytics import metrics


def detail(item,goals,kind,reasons):
    m=item["metrics"]
    spend_v=m["spend"]["value"]
    outcomes=m["outcomes"]["value"]
    spend=D(str(spend_v)) if spend_v is not None else None
    cpa_gap=None
    roas_gap=None
    if spend is not None and goals.target_cpa is not None and outcomes is not None and outcomes>=0:
        cpa_gap=max(D(0),spend-goals.target_cpa*D(str(outcomes)))
    if spend is not None and goals.target_roas and m["revenue"]["value"] is not None:
        roas_gap=max(D(0),spend-D(str(m["revenue"]["value"]))/goals.target_roas)
    exposure=max((gap for gap in (cpa_gap,roas_gap) if gap is not None),default=None)
    reasons_by_kind={
        "scale":("Test a bounded budget increase within the existing spend cap.",
                 "Check settled incremental CPA and ROAS against the configured targets before extending the change."),
        "reduce":("Review this campaign’s audience, creative and bid settings. Prepare a bounded reduction for manager approval.",
                  "Compare total qualifying outcomes and spend after settlement so efficiency does not hide a large volume loss."),
        "pause":("Review a temporary pause after checking conversion measurement and dependencies.",
                 "Recheck late conversions and measurement health before resuming."),
        "review":("Resolve the missing evidence or policy requirement before changing spend.",
                  "Reassess once the cited report, clearance or business requirement is complete.")
    }
    action,success=reasons_by_kind[kind]
    count=int(outcomes) if outcomes is not None else None
    minimum=max(30,goals.minimum_conversions)
    category="review required" if kind=="review" else "supported by observed data" if count is not None and count>=minimum else "limited observed sample"
    return {"action":action,"success_criteria":success,"financial_exposure":float(exposure) if exposure is not None else None,
            "exposure_basis":"Observed spend above a configured CPA or ROAS target. The larger gap is shown because both can describe the same spend.",
            "observed_spend":spend_v,"currency":item["currency"],"period":m["spend"]["period"],
            "confidence":category,"confidence_basis":[f"{count if count is not None else 'Unknown'} settled qualifying outcomes.",
                f"Stronger observed support requires at least {minimum} outcomes and complete applicable inputs.",
                "Historical response and future performance are separate judgments."],
            "risks":["Reporting delays and changes in demand, inventory, audience or tracking can change results."],
            "decision_changes":reasons if kind=="review" else
                 ["Revisit if settled outcomes, attribution definitions, spending limits or creative clearance change."],
            "limits":{"target_cpa":str(goals.target_cpa) if goals.target_cpa is not None else None,
                      "target_roas":str(goals.target_roas) if goals.target_roas is not None else None,
                      "min_conversions":goals.minimum_conversions}}


def observed_window(records,campaign_key,implemented_on):
    anchor=date.fromisoformat(implemented_on)
    before,after=[],[]
    for row in records:
        if row["campaign_key"]!=campaign_key:
            continue
        day=date.fromisoformat(row["date"])
        if anchor-timedelta(days=7)<=day<anchor: before.append(row)
        if anchor<day<=anchor+timedelta(days=7): after.append(row)
    old, new=metrics(before),metrics(after)
    totals=[len({row["date"] for row in period}) for period in (before,after)]
    observed=totals==[7,7] and old["outcomes"]["value"] is not None and new["outcomes"]["value"] is not None
    return {"status":"observed" if observed else "insufficient",
            "before":[(anchor-timedelta(days=7)).isoformat(),(anchor-timedelta(days=1)).isoformat()],
            "after":[(anchor+timedelta(days=1)).isoformat(),(anchor+timedelta(days=7)).isoformat()],
            "covered_days":totals,
            "metrics":{key:{"before":old[key]["value"],"after":new[key]["value"]}
                       for key in ("spend","outcomes","cpa","roas")} if observed else {},
            "evidence_ids":sorted(set(old["spend"]["source_ids"]+new["spend"]["source_ids"])),
            "interpretation":"Before and after evidence describes what happened. It does not establish impact from the decision."}
