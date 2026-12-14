"""Read-only marketing tools shared by live and offline investigations."""
from __future__ import annotations

from collections import defaultdict
from decimal import Decimal as D, InvalidOperation
import re

from .analytics import recommendations, summaries
from .contracts import PlanInput
from .diagnostics import comparison, delivery_signals, funnel, quality, risk_indicators
from .evaluate import evaluate_plan
from .intelligence import ExperimentInput, design_experiment
from .planning import plan_budget

MONEY_PATTERN = re.compile(r"(?:₹|\bINR\s*|\bUSD\s*|\$|\b(?:move|shift|reallocate|allocate|spend|budget of)\s+)(\d[\d,]*(?:\.\d{1,2})?)(?![\d%])",re.I)


def user_amount(question):
    match=MONEY_PATTERN.search(question)
    if not match:
        return None
    raw=match.group(1)
    if not re.fullmatch(r"\d+(?:\.\d{1,2})?|\d{1,3}(?:,\d{3})+(?:\.\d{1,2})?|\d{1,2}(?:,\d{2})*,\d{3}(?:\.\d{1,2})?",raw):
        return None
    following=question[match.end():].strip().lower()
    if following.startswith(("%","percent","day","week","month")):
        return None
    parsed=D(raw.replace(",",""))
    return parsed if 0<parsed<=D("1000000000") else None


class InvalidTool(ValueError):
    pass


class WorkspaceTools:
    def __init__(self,profile,goals,data,records,question,previous=None):
        self.profile,self.goals,self.data,self.records,self.question=profile,goals,data,records,question
        self.context=dict(previous or {})
        self.campaigns={x["key"]:x for x in data["campaigns"]}
        self.owned_ids={row["import_id"] for row in records}
        self.coverage=None
        self.current_records=[row for row in records if row["date"]>=data["start"]]
        self.currency=data["currency"]

    def source_context(self):
        return {"workspace":self.profile.name,"currency":self.currency,"objective":self.profile.objective,
                "segment":self.data["segment"],"period":[self.data["start"],self.data["end"]],
                "as_of":self.data["as_of"],"definition":next((segment for segment in self.data["segments"]
                    if segment["id"]==self.data["segment"]),None),
                "campaigns":[{"key":x["key"],"name":x["name"]} for x in list(self.campaigns.values())[:40]],
                "known_source_ids":sorted(self.owned_ids)[:30],
                "prior_context":self.context}

    def first_tool(self,name,**args):
        return dict(action="tool",tool=name,period_days=args.get("days"),campaign_key=args.get("campaign"),
                    target_campaign_key=args.get("target"),amount=str(args["amount"]) if args.get("amount") else None,
                    evidence_id=args.get("evidence"),result_ids=[])

    def budget_value(self,request):
        explicit=user_amount(self.question)
        if explicit is None and re.search(r"\b(?:same|that) amount\b",self.question,re.I):
            prior=self.context.get("amount")
            explicit=D(prior) if prior else None
        if request is None:
            return explicit
        try:
            proposed=D(request)
        except InvalidOperation:
            raise InvalidTool("Use an explicit positive amount from the user's request.") from None
        if not proposed.is_finite() or explicit is None or proposed!=explicit:
            raise InvalidTool("The scenario amount must match the user's explicit request.")
        return proposed

    def scoped(self,key):
        if key is None:
            return None
        if key not in self.campaigns:
            raise InvalidTool("That campaign key is outside the current reporting segment.")
        return self.campaigns[key]

    def for_campaign(self,key):
        return self.current_records if key is None else [row for row in self.current_records if row["campaign_key"]==key]

    def contribution(self,days):
        if self.coverage is None or self.coverage[0]!=days:
            self.coverage=(days,comparison(self.records,days,self.goals.gross_margin))
        return self.coverage[1]

    def forecast_scope(self):
        coverage=self.context.get("coverage") or {}
        if coverage.get("same_daily_scope") and not coverage.get("reason") and coverage.get("current_period"):
            period=coverage["current_period"]
            comparable=[r for r in self.records if period[0]<=r["date"]<=period[1]]
            return period,{item["key"]:item for item in summaries(comparable,self.goals.gross_margin)}
        return [self.data["start"],self.data["end"]],self.campaigns

    def best_recipient(self,donor):
        _,candidates=self.forecast_scope()
        choices=recommendations(list(candidates.values()),self.goals,0,budget_currency=self.profile.currency)
        eligible={r["campaign_key"] for r in choices if r["kind"]=="scale"}
        def score(item):
            key="cpa" if self.profile.objective=="conversions" else "roas"
            value=item["metrics"][key]["value"]
            return (-value if key=="cpa" else value) if value is not None else float("-inf")
        chosen=max((item for key,item in candidates.items() if key in eligible and key!=donor),
                   key=score,default=None)
        return chosen["key"] if chosen else None

    def simulate(self,source,target,amount):
        if amount is None:
            return {"status":"insufficient","missing":["Specify an amount in the reporting currency."],"evidence_ids":[]}
        if self.currency != self.profile.currency:
            return {"status":"insufficient","missing":["Budget currency must match the selected segment."],"evidence_ids":[]}
        if source is not None and (target is None or source["key"]==target["key"]):
            return {"status":"insufficient","missing":["Select different named donor and recipient campaigns."],"evidence_ids":[]}
        forecast_period=[self.data["start"],self.data["end"]]
        if source:
            forecast_period,timed=self.forecast_scope()
            if source["key"] not in timed or target["key"] not in timed:
                return {"status":"insufficient","missing":["Both campaigns need settled evidence in the retained reporting period."],"evidence_ids":[]}
            source=timed[source["key"]]
            target=timed[target["key"]]
        targets=[target] if target else list(self.campaigns.values())
        goals=self.goals
        donor_rate=None
        donor_roas=None
        if source:
            measured=source["metrics"]
            observed_spend=D(str(measured["spend"]["value"] or 0))
            orders=measured["outcomes"]["value"]
            if observed_spend<amount or orders is None or not observed_spend:
                return {"status":"hold","missing":["The donor needs settled outcomes and at least the proposed transfer in comparable observed spend."],
                        "evidence_ids":source["evidence_ids"]}
            donor_rate=D(str(orders))/observed_spend
            donor_roas=measured["roas"]["value"]
            goals=goals.model_copy(update={"remaining_budget":amount})
        if self.currency in {"JPY","KRW","VND"} and amount%1:
            raise InvalidTool("Use a whole-unit amount in this currency.")
        model=PlanInput(budget=amount,segment=self.data["segment"])
        plan=plan_budget(targets,self.profile,goals,model)
        audit=evaluate_plan(plan,targets,goals,amount,model)
        if any(test["status"]=="verified_violation" for test in audit.values()):
            return {"status":"hold","missing":["The independent budget audit rejected the proposed allocation."],"evidence_ids":[]}
        moved=D(plan["funded"])
        rates=plan["expected_orders"]
        record={"status":plan["status"],"amount_requested":str(amount),"amount_allocated":plan["funded"],
                "unallocated":plan["unallocated"],"allocations":plan["allocations"],
                "assumptions":plan["assumptions"],"missing":plan["diagnostics"]+[a["reasons"][0] for a in plan["excluded"][:5]],
                "evidence_ids":sorted(set(ref for a in plan["allocations"] for ref in a["evidence_ids"])),
                "verification":audit,"expected_outcomes":rates,"expected_revenue":plan["expected_revenue"],
                "forecast_period":forecast_period}
        if source:
            lost=moved*donor_rate
            record.update(donor=source["name"],retained_by_donor=str(amount-moved),
                          incremental_workspace_spend="0",net_outcome_change=round(float(D(str(rates))-lost),2),
                          net_revenue_change=round(float(D(str(plan["expected_revenue"]))-moved*D(str(donor_roas))),2)
                            if donor_roas is not None and plan["expected_revenue"] is not None else None)
            record["evidence_ids"]=sorted(set(record["evidence_ids"]+source["evidence_ids"]))
            record["assumptions"]=record["assumptions"]+["Donor loss is estimated at its observed average rate. Media delivery and recipient response can differ."]
        self.context["amount"]=str(amount)
        return record

    def execute(self,step):
        name=step.tool
        if step.action!="tool" or not name or step.result_ids:
            raise InvalidTool("Select a registered tool and leave result IDs empty.")
        if step.campaign_key and name not in {"get_campaign_metrics","get_campaign_breakdown","analyse_conversion_funnel",
                     "simulate_budget_change","optimise_campaign_budget"}:
            raise InvalidTool("This tool does not accept a campaign key.")
        if step.target_campaign_key and name!="simulate_budget_change":
            raise InvalidTool("Only a reallocation simulation accepts a recipient key.")
        if step.amount and name not in {"simulate_budget_change","optimise_campaign_budget"}:
            raise InvalidTool("This tool does not accept an amount.")
        if step.evidence_id and name not in {"retrieve_evidence","verify_recommendation"}:
            raise InvalidTool("This tool does not accept an evidence identifier.")
        campaign=self.scoped(step.campaign_key)
        target=self.scoped(step.target_campaign_key)
        days=step.period_days or self.context.get("period_days",14)
        if not isinstance(days,int) or not 1<=days<=90:
            raise InvalidTool("Choose a period between 1 and 90 days.")
        if name=="get_workspace_context":
            return {"status":"calculated",**self.source_context(),"evidence_ids":[]}
        if name=="get_business_objectives":
            goals=self.goals.model_dump(mode="json")
            return {"status":"calculated","objective":self.profile.objective,"goals":goals,"evidence_ids":[]}
        if name in {"get_campaign_metrics","get_campaign_breakdown"}:
            chosen=[campaign] if campaign else list(self.campaigns.values())[:10]
            self.context.update(focused_campaign=campaign["key"]) if campaign else None
            return {"status":"calculated" if chosen else "insufficient",
                    "campaigns":[{"campaign":item["name"],"key":item["key"],"metrics":{k:item["metrics"][k]["value"]
                        for k in ("spend","revenue","outcomes","cpa","roas","ctr","cpc","cvr","aov")},
                        "entities": [{"name":e["name"],"outcomes":e["metrics"]["outcomes"]["value"],
                        "spend":e["metrics"]["spend"]["value"]} for e in item["entities"][:10]]
                            if name=="get_campaign_breakdown" else []} for item in chosen],
                    "evidence_ids":sorted({x for c in chosen for x in c["evidence_ids"]})}
        if name in {"compare_reporting_periods","investigate_performance_drop"}:
            self.context["period_days"]=days
            compared=self.contribution(days)
            self.context["coverage"]=compared["coverage"]
            contributors=compared.get("contributors",[])
            if contributors and contributors[0]["delta_roas"]<0:
                self.context["focused_campaign"]=contributors[0]["key"]
            if name=="investigate_performance_drop":
                risk=risk_indicators(self.records,self.data,self.goals)["findings"]
                return {**compared,"risks":risk,"evidence_ids":sorted(set(compared["evidence_ids"]+
                     [source for finding in risk for source in finding["evidence_ids"]]))}
            return compared
        if name=="inspect_data_quality":
            return quality(self.current_records,self.data)
        if name=="analyse_conversion_funnel":
            return funnel(self.for_campaign(step.campaign_key),self.goals.gross_margin)
        if name=="analyse_creative_performance":
            return delivery_signals(self.records,self.data,days)
        if name in {"detect_budget_waste","verify_recommendation"}:
            choices=self.data["recommendations"]
            if name=="verify_recommendation" and step.evidence_id:
                choices=[c for c in choices if c["id"]==step.evidence_id]
                if not choices:
                    raise InvalidTool("That recommendation is not current in this workspace and segment.")
            items=[]
            for rec in choices[:10]:
                items.append({"campaign":rec["campaign"],"key":rec["campaign_key"],"decision":rec["kind"],
                    "reason":rec["reasons"][0],"spend":rec["metrics"]["spend"]["value"],
                    "cpa":rec["metrics"]["cpa"]["value"],"recommendation_id":rec["id"],
                    "financial_exposure":rec.get("financial_exposure"),"evidence_ids":rec["evidence_ids"]})
            return {"status":"calculated" if items else "insufficient","items":items,
                    "evidence_ids":sorted({x for item in items for x in item["evidence_ids"]}),
                    "assumptions":["Exposure describes observed spend or distance to a target. It is not attributable waste."]}
        if name=="retrieve_evidence":
            source=step.evidence_id
            if source not in self.owned_ids:
                raise InvalidTool("Unknown source in this reporting segment.")
            selected=[row for row in self.records if row["import_id"]==source]
            return {"status":"calculated","rows":len(selected),"reported_dates":sorted({r["date"] for r in selected}),
                    "evidence_ids":[source]}
        if name in {"simulate_budget_change","optimise_campaign_budget"}:
            value=self.budget_value(step.amount)
            return self.simulate(campaign if target else None,target or campaign,value)
        if name=="design_ab_test":
            return {**design_experiment(ExperimentInput(question=self.question[:300],
                        change="a single marketer-selected variable"),self.goals),
                    "missing":["Specify a single change, baseline conversion rate, recruitment capacity, and eligible budget."],
                    "evidence_ids":[]}
        raise InvalidTool("This tool is unavailable.")
