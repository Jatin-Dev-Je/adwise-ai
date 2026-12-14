"""Observational diagnostics over compatible, cutoff-visible reporting rows."""
from collections import defaultdict
from datetime import date, timedelta
from decimal import Decimal as D
from statistics import median
from itertools import permutations

from .analytics import metrics, ratio, summaries

ZERO = D(0)


def sample(series):
    return [min(row["date"] for row in series), max(row["date"] for row in series)] if series else []


def amount(stats, key):
    value = stats[key]["value"]
    return D(str(value)) if value is not None else None


def previous_windows(rows, days):
    daily = defaultdict(set)
    for row in rows:
        if row["reporting_status"] == "settled":
            daily[row["date"]].add((row["campaign_key"],row["ad_set_id"],row["ad_id"]))
    if not daily:
        return [], [], {"excluded_recent_days": 0, "reason": "No settled days are visible."}
    # Use the last fully represented day in the recent cohort. New campaigns and
    # incomplete publications must not silently masquerade as a performance change.
    last = date.fromisoformat(max(daily))
    recent = [day for day in daily if (last-date.fromisoformat(day)).days < days]
    count = max(len(daily[day]) for day in recent)
    anchor = max(date.fromisoformat(day) for day in recent if len(daily[day])==count)
    cut = anchor - timedelta(days=days)
    prior = cut - timedelta(days=days)
    after, before = [], []
    for row in rows:
        if cut.isoformat() < row["date"] <= anchor.isoformat():
            after.append(row)
        elif prior.isoformat() < row["date"] <= cut.isoformat():
            before.append(row)
    info = {"excluded_recent_days": (date.fromisoformat(max(row["date"] for row in rows))-anchor).days,
            "required_days_per_period":days, "prior_period":sample(before), "current_period":sample(after),
            "same_daily_scope":len({frozenset(daily.get((anchor-timedelta(days=i)).isoformat(),set()))
                                   for i in range(2*days)})==1}
    for subset in (before,after):
        if len({row["date"] for row in subset}) != days or any(row["reporting_status"]!="settled" for row in subset):
            return [], [], {**info, "reason": "Both periods need the requested number of settled dates."}
    if not info["same_daily_scope"]:
        return [], [], {**info,"reason":"The periods do not have the same observed reporting coverage. Confirm delivery and publication completeness before comparison."}
    return before,after,info


def comparison(rows, days, margin=None):
    before,after,coverage=previous_windows(rows,days)
    if not after:
        return {"status":"insufficient","coverage":coverage,"findings":[],"evidence_ids":[]}
    old,new=metrics(before,margin),metrics(after,margin)
    selected=("spend","revenue","outcomes","roas","cpa","ctr","cpc","cvr","aov")
    changes={}
    for key in selected:
        a,b=old[key]["value"],new[key]["value"]
        changes[key]={"previous":a,"current":b,"unit":new[key]["unit"],
                      "change_pct":round((b-a)/abs(a)*100,4) if a not in (None,0) and b is not None else None,
                      "formula":new[key]["formula"]}
    decomposition=[]
    drivers=[]
    contributors=[]
    total_old,total_new=(amount(s,"spend") for s in (old,new))
    sales_old,sales_new=(amount(s,"revenue") for s in (old,new))
    if total_old and total_new and sales_old is not None and sales_new is not None:
        def add(label, number):
            decomposition.append({"factor":label,"delta_roas":float(number)})
        add("Attributed revenue change",(sales_new-sales_old)*(1/total_old+1/total_new)/2)
        add("Total spend change",(1/total_new-1/total_old)*(sales_new+sales_old)/2)
        old_clicks=old["cvr"]["inputs"]["cvr_clicks"]
        new_clicks=new["cvr"]["inputs"]["cvr_clicks"]
        old_orders,new_orders=(amount(s,"outcomes") for s in (old,new))
        if old_clicks and new_clicks and D(old_clicks)>0 and D(new_clicks)>0 and old_orders and new_orders:
            start=(D(old_clicks)/total_old,old_orders/D(old_clicks),sales_old/old_orders)
            finish=(D(new_clicks)/total_new,new_orders/D(new_clicks),sales_new/new_orders)
            effects=[ZERO,ZERO,ZERO]
            for ordering in permutations(range(3)):
                current=list(start)
                for factor in ordering:
                    previous=current[0]*current[1]*current[2]
                    current[factor]=finish[factor]
                    effects[factor]+=current[0]*current[1]*current[2]-previous
            drivers=[{"factor":name,"delta_roas":float(delta/6)} for name,delta in zip(
                     ("Link clicks per amount spent","Qualifying outcomes per link click","Attributed revenue per outcome"),effects)]
        old_campaigns = {c["key"]:c for c in summaries(before,margin)}
        for campaign in summaries(after,margin):
            original=old_campaigns.get(campaign["key"])
            if original:
                a,b=amount(original["metrics"],"revenue"),amount(campaign["metrics"],"revenue")
                if a is not None and b is not None:
                    contributors.append({"key":campaign["key"],"campaign":campaign["name"],
                                         "delta_roas":float(b/total_new-a/total_old),
                                         "previous_revenue":float(a),"current_revenue":float(b),
                                         "evidence_ids":sorted(set(original["evidence_ids"]+campaign["evidence_ids"]))})
        contributors.sort(key=lambda item:item["delta_roas"])
    findings=[]
    for metric, direction, title in (("roas",-1,"ROAS declined"),("cpa",1,"Cost per outcome increased"),
                                      ("cpc",1,"Cost per click increased"),("ctr",-1,"Click-through rate declined"),
                                      ("cvr",-1,"Conversion rate declined"),("aov",-1,"Average order value fell")):
        delta=changes[metric]["change_pct"]
        if delta is not None and delta*direction>=5:
            findings.append({"kind":metric,"title":title,"magnitude":delta,
                             "when":coverage["current_period"],"where":"Selected reporting segment",
                             "confidence":"Matched settled periods",
                             "financial_exposure":changes["spend"]["current"],
                             "explanation":"Observed period difference. Pricing, audience mix, creative and external demand may have changed.",
                             "next_step":"Review the campaign contribution and the underlying delivery records.",
                             "missing":"Controlled evidence is needed to attribute causality."})
    shares=[amount(c["metrics"],"revenue") for c in summaries(after,margin)]
    concentration=max(shares)/sales_new if shares and sales_new and sales_new>0 and all(x is not None and x>=0 for x in shares) else None
    return {"status":"calculated","coverage":coverage,"changes":changes,"decomposition":decomposition,"funnel_drivers":drivers,
            "contributors":contributors,"revenue_concentration":float(concentration) if concentration is not None else None,
            "findings":findings,"evidence_ids":sorted(set(old["spend"]["source_ids"]+new["spend"]["source_ids"])),
            "assumptions":["Scope, reporting dates and definitions are held comparable.",
                           "ROAS contributions explain the arithmetic of the change. Causal attribution requires other evidence.",
                           "CPC, CTR, CVR and AOV use distinct denominators. A missing link-click or purchase-value input stays unknown."]}


def funnel(rows, margin):
    m=metrics(rows,margin)
    impressions=amount(m,"impressions")
    raw_clicks=[r["values"].get("link_clicks") for r in rows]
    clicks=sum((D(x) for x in raw_clicks),ZERO) if rows and all(x is not None for x in raw_clicks) else None
    outcomes=amount(m,"outcomes")
    rate=ratio(outcomes,clicks)
    return {"status":"calculated" if rate is not None else "insufficient",
            "impressions":float(impressions) if impressions is not None else None,
            "link_clicks":float(clicks) if clicks is not None else None,
            "outcomes":float(outcomes) if outcomes is not None else None,
            "link_conversion_ratio":float(rate) if rate is not None else None,
            "evidence_ids":m["spend"]["source_ids"],
            "assumptions":["These are aggregate advertising events. They do not track the same people through a funnel."]}


def quality(rows,data):
    missing={field:sum(row["values"].get(field) is None for row in rows)
             for field in ("impressions","link_clicks","revenue","new_customers","purchase_revenue")}
    return {"status":"calculated","rows":len(rows),"missing_counts":missing,"delayed_rows":data["delayed_rows"],
            "reporting_segments":len(data["segments"]),"pending_rows":sum(r["reporting_status"]!="settled" for r in rows),
            "evidence_ids":data["metrics"]["spend"]["source_ids"],
            "assumptions":["Only the selected segment contributes to financial metrics.",
                           "Delayed row counts include all reports in this workspace."]}


def risk_indicators(rows,data,goals):
    daily=defaultdict(lambda:defaultdict(lambda:ZERO))
    for row in rows:
        if row["reporting_status"]=="settled":
            daily[row["campaign_key"]][row["date"]]+=D(row["values"]["spend"])
    findings=[]
    for item in data["campaigns"]:
        m=item["metrics"]
        contribution=amount(m,"contribution")
        estimated=amount(m,"estimated_contribution")
        if contribution is not None and contribution<0 or contribution is None and estimated is not None and estimated<0:
            value=contribution if contribution is not None else estimated
            findings.append({"kind":"contribution","where":item["name"],"when":m["spend"]["period"],
                             "magnitude":float(value),"confidence":"Observed variable costs" if contribution is not None else "Configured margin assumption",
                             "financial_exposure":float(abs(value)),
                             "next_step":"Confirm fulfilment and margin inputs before changing spend.",
                             "evidence_ids":item["evidence_ids"]})
        ordered=sorted(daily[item["key"]].items())
        if len(ordered)>=15:
            latest_day,last=ordered[-1]
            prior=ordered[-15:-1]
            if {(date.fromisoformat(latest_day)-date.fromisoformat(day)).days for day,_ in prior}!=set(range(1,15)):
                continue
            middle=median(value for _,value in prior)
            mad=median(abs(value-middle) for _,value in prior)
            if middle>0 and last>middle*D("1.5") and last-middle>3*mad:
                findings.append({"kind":"spend_spike","where":item["name"],"when":[latest_day,latest_day],
                          "magnitude":float(last-middle),"confidence":"Settled day vs 14-day median; 50% and 3-MAD thresholds",
                          "financial_exposure":float(last),
                          "next_step":"Check budget edits, delivery mix and measurement maturity.",
                          "evidence_ids":item["evidence_ids"]})
    return {"findings":findings,"remaining_budget":str(goals.remaining_budget) if goals.remaining_budget is not None else None,
            "monthly_budget":str(goals.monthly_budget) if goals.monthly_budget is not None else None}


def delivery_signals(rows,data,days):
    old,new,coverage=previous_windows(rows,days)
    if not new:
        return {"status":"insufficient","coverage":coverage,"findings":[],"evidence_ids":[]}
    def history(records):
        grouped=defaultdict(list)
        for row in records:
            if row["creative_id"]:
                grouped[row["creative_id"]].append(row)
        return grouped
    prior=history(old)
    findings=[]
    for key, batch in history(new).items():
        initial=prior.get(key,[])
        def ctr(entries):
            entries_stats=metrics(entries)
            return amount(entries_stats,"ctr")
        b,c=ctr(initial),ctr(batch)
        impression_counts=[amount(metrics(subset),"impressions") for subset in (initial,batch)]
        if b and c is not None and all(value and value>=1000 for value in impression_counts) and c<b*D(".8"):
            frequency={}
            for label, samples in (("previous",initial),("current",batch)):
                available=[]
                for row in samples:
                    impressions,reach=(row["values"].get(k) for k in ("impressions","reach"))
                    if impressions and reach and D(reach)>0:
                        available.append(D(impressions)/D(reach))
                frequency[label]=round(float(median(available)),4) if available else None
            findings.append({"creative_id":key,"campaign":batch[0]["campaign_name"],
                             "prior_ctr":float(b),"current_ctr":float(c),"daily_frequency_median":frequency,
                             "finding":"Creative engagement weakened. Fatigue and audience saturation are hypotheses.",
                             "missing":"Unique cross-day audience reach, exposure cohorts and a controlled creative comparison.",
                             "evidence_ids":sorted(set(r["import_id"] for r in initial+batch))})
    return {"status":"calculated","coverage":coverage,"findings":findings,
            "evidence_ids":sorted(set(r["import_id"] for r in old+new))}
