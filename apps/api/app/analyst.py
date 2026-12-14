"""Model-directed investigation with deterministic evidence and output boundaries."""
from __future__ import annotations

import json
import re
import time
from pydantic import ValidationError

from . import ai_ledger as ledger
from .analyst_tools import InvalidTool, WorkspaceTools, user_amount
from .providers import ProviderError, Step

MAX_TOOLS=5
TIME_LIMIT=32


def inferred_days(question, context):
    explicit=re.search(r"\b(?:last|past|previous|over|for)\s+(\d{1,2})\s+(days?|weeks?)\b",question,re.I)
    if explicit:
        return min(90,max(1,int(explicit[1])*(7 if explicit[2].lower().startswith("week") else 1)))
    if re.search(r"\b(?:last|this|previous) week\b",question,re.I):
        return 7
    if re.search(r"\b(?:last|this|previous) month\b",question,re.I):
        return 30
    return context.get("period_days",14)


def offline_steps(tools):
    q=tools.question.casefold()
    days=inferred_days(q,tools.context)
    matches=[c for c in tools.campaigns.values() if c["name"].casefold() in q]
    matches.sort(key=lambda c:q.index(c["name"].casefold()))
    intent=tools.first_tool
    if not tools.data["rows"]:
        return [intent("inspect_data_quality")]
    if re.search(r"\b(move|shift|reallocate|transfer)\b",q):
        focus=matches[0]["key"] if matches else tools.context.get("focused_campaign")
        if focus not in tools.campaigns:
            return [intent("get_campaign_metrics"),intent("inspect_data_quality")]
        selected=matches[1]["key"] if len(matches)>1 else None
        if selected is None and re.search(r"\b(best|top|strongest)\b",q):
            selected=tools.best_recipient(focus)
        if selected:
            return [intent("simulate_budget_change",campaign=focus,target=selected,amount=user_amount(q))]
        return [intent("get_campaign_metrics",campaign=focus)]
    if re.search(r"\b(budget|spend)\b",q) and (user_amount(q) or re.search(r"\b(scenario|simulate|allocate|optimise|what happens if)\b",q)):
        return [intent("optimise_campaign_budget",amount=user_amount(q))]
    if re.search(r"\b(funnel|drop.off|link clicks)\b",q):
        return [intent("analyse_conversion_funnel",campaign=matches[0]["key"] if matches else None),
                intent("inspect_data_quality")]
    if re.search(r"\b(fatigue|saturation|creatives?)\b",q):
        return [intent("analyse_creative_performance",days=days),intent("inspect_data_quality")]
    if re.search(r"\b(attribution|incomplete|data quality|delay|missing)",q):
        return [intent("inspect_data_quality")]
    if re.search(r"\b(test|experiment|a/b)\b",q):
        return [intent("design_ab_test")]
    if re.search(r"\b(contribut|declin|fall|fell|dropped|worse|ris(?:e|ing)|increas|compare|chang|last|prior|trend|anomal|spike)",q):
        preferred="investigate_performance_drop" if re.search(r"\b(why|decline|contributed|drop|anomal|spike)",q) else "compare_reporting_periods"
        return [intent(preferred,days=days),intent("inspect_data_quality")]
    if re.search(r"\b(pause|spend|wast|scal|recommend)",q):
        return [intent("detect_budget_waste")]
    if re.search(r"\b(metrics|campaign|cpa|roas|performance|overview)",q):
        return [intent("get_campaign_breakdown" if matches else "get_campaign_metrics",
                       campaign=matches[0]["key"] if matches else None)]
    if re.search(r"\b(goal|objective|guardrail|target)",q):
        return [intent("get_business_objectives")]
    return []


def financial_intent(question):
    if re.search(r"\b(move|shift|reallocate|transfer)\b",question,re.I):
        return "transfer"
    if user_amount(question) and re.search(r"\b(budget|allocate|simulate|spend)\b",question,re.I):
        return "budget"
    return None


def validate_step(step,tools,blocks):
    if step.action=="finish":
        if any(getattr(step, attr) is not None for attr in ("tool","period_days","campaign_key","target_campaign_key","amount","evidence_id")):
            raise InvalidTool("A finish step accepts verified result IDs only.")
        keys={block["id"] for block in blocks}
        if not step.result_ids or len(set(step.result_ids))!=len(step.result_ids) or any(x not in keys for x in step.result_ids):
            raise InvalidTool("Select unique result IDs produced by evidence tools in this turn.")
        chosen=[b for b in blocks if b["id"] in step.result_ids]
        intent=financial_intent(tools.question)
        if intent=="transfer" and not any(b["tool"]=="simulate_budget_change" for b in chosen):
            raise InvalidTool("A requested transfer needs a scenario calculation or an explicit missing-input finding.")
        if intent=="budget" and not any(b["tool"] in {"simulate_budget_change","optimise_campaign_budget"} for b in chosen):
            raise InvalidTool("Include the verified budget calculation.")
        return
    if step.tool in {"compare_reporting_periods","investigate_performance_drop","analyse_creative_performance"}:
        expected=inferred_days(tools.question,tools.context)
        if step.period_days is not None and step.period_days!=expected:
            raise InvalidTool("The period must match the question or preserved conversation period.")
    if step.tool=="simulate_budget_change" and financial_intent(tools.question)=="transfer":
        if not step.campaign_key or not step.target_campaign_key:
            raise InvalidTool("A transfer needs both a donor and a recipient.")
        if re.search(r"\bthat campaign\b",tools.question,re.I):
            prior=tools.context.get("focused_campaign")
            if prior is None or step.campaign_key!=prior:
                raise InvalidTool("Use the campaign identified in the previous investigation as the donor.")
        if re.search(r"\b(best|strongest|top.performing)\b",tools.question,re.I):
            expected=tools.best_recipient(step.campaign_key)
            if expected!=step.target_campaign_key:
                raise InvalidTool("Recipient must match the highest-ranked eligible campaign in the retained period.")


def verified_block(step, tools, number):
    result=tools.execute(step)
    refs=result.get("evidence_ids",[])
    if not set(refs)<=tools.owned_ids:
        raise InvalidTool("A tool produced source IDs outside the selected reporting evidence.")
    return {"id":f"result_{number}","tool":step.tool,"parameters":step.model_dump(exclude={"action","tool","result_ids"},exclude_none=True),
            "status":result["status"],"result":result,"evidence_ids":refs}


def concise(block):
    result=block["result"]
    # Limit provider context while retaining choices and key deterministic fields.
    keep={k:v for k,v in result.items() if k not in ("verification","reported_dates","campaigns","findings","observations")}
    for key in ("items","contributors","allocations"):
        if isinstance(keep.get(key),list):
            keep[key]=keep[key][:5]
    if "campaigns" in result:
        keep["campaigns"]=[{k:v for k,v in row.items() if k!="entities"} for row in result["campaigns"][:6]]
    if "findings" in result:
        keep["findings"]=result["findings"][:4]
    out={"id":block["id"],"tool":block["tool"],"result":keep}
    raw=json.dumps(out,ensure_ascii=True,separators=(",",":"))
    return out if len(raw)<=5000 else {"id":block["id"],"tool":block["tool"],
                                        "status":block["status"],"evidence_ids":block["evidence_ids"][:10]}


def live_steps(db,wid,provider,tools,version,counts):
    blocks=[]
    feedback=""
    failures=0
    seen=set()
    deadline=time.monotonic()+TIME_LIMIT
    while len(blocks)<=MAX_TOOLS and counts["attempted"]<ledger.MAX_TURN_ATTEMPTS and time.monotonic()<deadline:
        packet={"question":tools.question,"dataset_version":version,"workspace":tools.source_context(),
                "available_results":[concise(b) for b in blocks[-4:]],"validation_feedback":feedback,
                "tools_remaining":MAX_TOOLS-len(blocks),"required_period_days":inferred_days(tools.question,tools.context)}
        if len(json.dumps(packet,ensure_ascii=True).encode())>32_768:
            return [],blocks,"provider_context_limit"
        key=ledger.key_for(wid,provider,packet)
        stored=ledger.cached(db,wid,key)
        usage=None
        completion=None
        cost=None
        started=time.monotonic()
        try:
            if stored:
                step=Step.model_validate(stored.step)
                counts["cached"]+=1
            else:
                quote=provider.quote(packet)
                usage=ledger.reserve(db,wid,provider,quote)
                counts["attempted"]+=1
                completion=provider.complete(packet,max(.2,min(8,deadline-time.monotonic())))
                counts["successful"]+=1
                cost=provider.cost(completion)
                if cost is None:
                    counts["unmetered_attempts"]+=1
                else:
                    counts["cost_micros"]+=cost
                step=Step.model_validate_json(completion.text)
                counts["schema_valid"]+=1
            validate_step(step,tools,blocks)
            if step.action=="finish":
                if usage:
                    ledger.reconcile(db,usage,cost,completion,"completed",started)
                    ledger.save_cache(db,wid,key,step)
                return [next(b for b in blocks if b["id"]==k) for k in step.result_ids],blocks,None
            if len(blocks)==MAX_TOOLS:
                raise InvalidTool("The tool limit is reached. Finish with the result IDs already available.")
            normalized=json.dumps(step.model_dump(),sort_keys=True)
            if normalized in seen:
                raise InvalidTool("That request already ran. Use its result or choose a different tool.")
            block=verified_block(step,tools,len(blocks)+1)
            blocks.append(block)
            seen.add(normalized)
            counts["accepted"]+=int(usage is not None)
            feedback=""
            if usage:
                ledger.reconcile(db,usage,cost,completion,"accepted",started)
                ledger.save_cache(db,wid,key,step)
        except ProviderError as exc:
            if usage:
                ledger.reconcile(db,usage,None if exc.uncertain else 0,None,exc.status,started)
                counts["unmetered_attempts"]+=int(exc.uncertain)
            failures+=1
            feedback=exc.status
            if not exc.retry or failures>=2:
                return [],blocks,feedback
        except (ValidationError,InvalidTool) as exc:
            counts["rejected"]+=1
            status="schema_invalid" if isinstance(exc,ValidationError) else "semantic_rejected"
            if completion and not completion.text:
                status="empty"
            if usage:
                ledger.reconcile(db,usage,cost,completion,status,started)
            failures+=1
            feedback=str(exc) if isinstance(exc,InvalidTool) else "Return the complete structured step with every field and nulls where unused."
            if failures>=2:
                return [],blocks,status
    return [],blocks,"investigation_limit"


def render(selected,tools):
    answers=[]
    missing=[]
    rows=[]
    references=set()
    for block in selected:
        name,r=block["tool"],block["result"]
        references.update(block["evidence_ids"])
        if isinstance(r.get("missing"),list):
            missing.extend(r["missing"])
        if name in {"compare_reporting_periods","investigate_performance_drop"}:
            if r["status"]=="insufficient":
                missing.append(r["coverage"]["reason"])
                continue
            roas=r["changes"]["roas"]
            old,new=r["coverage"]["prior_period"],r["coverage"]["current_period"]
            if roas["previous"] is not None and roas["current"] is not None:
                direction="rose" if roas["current"]>roas["previous"] else "fell" if roas["current"]<roas["previous"] else "was unchanged"
                answers.append(f"ROAS {direction} from {roas['previous']:.2f}× to {roas['current']:.2f}×. The comparison uses {old[0]} to {old[1]} versus {new[0]} to {new[1]}.")
                if r["contributors"] and r["contributors"][0]["delta_roas"]<0:
                    top=r["contributors"][0]
                    answers.append(f"{top['campaign']} had the largest negative arithmetic contribution ({top['delta_roas']:.2f}×). This shows where the change appeared.")
            else:
                missing.append("ROAS requires complete attributed revenue and positive spend in both periods.")
        elif name in {"detect_budget_waste","verify_recommendation"}:
            rows.extend(r["items"][:5])
            answers.append("These campaigns are ordered for review against the current business targets.") if r["items"] else None
        elif name in {"simulate_budget_change","optimise_campaign_budget"}:
            if r["status"]=="feasible":
                answers.append(f"The scenario allocates {tools.currency} {r['amount_allocated']} of {r['amount_requested']}.")
                if r.get("donor"):
                    answers.append(f"From {r['donor']}, the modeled net change is {r['net_outcome_change']:+.2f} outcomes at unchanged total spend. The forecast uses {r['forecast_period'][0]} to {r['forecast_period'][1]}.")
            elif r["status"]=="hold":
                answers.append("The verified scenario holds this budget.")
        elif name=="inspect_data_quality":
            answers.append(f"The reporting segment contains {r['rows']} visible rows. {r['delayed_rows']} workspace rows were unavailable at the cutoff.")
            if not r["rows"]:
                missing.append("Import a performance report and select a compatible segment.")
        elif name=="analyse_conversion_funnel":
            answers.append("The funnel shows observed report stages and missing inputs.")
        elif name=="analyse_creative_performance":
            answers.append("The creative comparison uses reported delivery. Fatigue remains a hypothesis.")
            if r["status"]=="insufficient":
                missing.append(r["coverage"]["reason"])
        elif name=="get_campaign_metrics" or name=="get_campaign_breakdown":
            answers.append("These campaign metrics use the current reporting scope and settled outcomes where available.")
        elif name=="design_ab_test":
            answers.append("The proposed experiment still needs parameters to establish sample and cost feasibility.")
        elif name=="get_business_objectives":
            answers.append("These are the workspace objectives and configured decision limits.")
        elif name=="retrieve_evidence":
            answers.append("The linked report is visible in this workspace and backed the selected segment.")
    if financial_intent(tools.question)=="transfer" and not any(b["tool"]=="simulate_budget_change" for b in selected):
        missing.append("Name the donor and recipient campaigns and confirm the amount. There is no verified transfer yet.")
    if not answers and not missing:
        missing.append("Ask about a reporting period, a named campaign, an efficiency target or a specific budget scenario.")
    return " ".join(answers) or "The available evidence is insufficient to answer this request.",list(dict.fromkeys(missing)),rows,sorted(references)


def run_analyst(db,wid,version,profile,goals,data,records,question,previous,provider=None,unavailable=None):
    tools=WorkspaceTools(profile,goals,data,records,question,previous)
    start=time.monotonic()
    counts={k:0 for k in ("attempted","successful","schema_valid","accepted","rejected","cached","contributions","cost_micros","unmetered_attempts")}
    offline=offline_steps(tools)
    if provider:
        selected,attempted,fallback=live_steps(db,wid,provider,tools,version,counts)
    else:
        selected,attempted,fallback=[],[],unavailable
    if selected:
        offline_names={step["tool"] for step in offline}
        counts["contributions"]=sum(block["tool"] not in offline_names for block in selected)
        mode=provider.mode if counts["attempted"] else provider.mode+"_cached"
        trace=attempted
    else:
        mode="local"
        trace=[]
        tools=WorkspaceTools(profile,goals,data,records,question,previous)
        for raw in offline[:MAX_TOOLS]:
            step=Step.model_validate(raw)
            try:
                validate_step(step,tools,trace)
                trace.append(verified_block(step,tools,len(trace)+1))
            except InvalidTool:
                continue
        selected=trace
    answer,missing,rows,evidence=render(selected,tools)
    events=[{"tool":block["tool"],"status":"completed","parameters":block["parameters"],
              "result":{"finding_status":block["status"],"evidence_ids":block["evidence_ids"]}}
             for block in trace]
    events.append({"tool":"verify_evidence","status":"completed","parameters":{"segment":data["segment"]},
                   "result":{"verified_source_ids":evidence,"workspace_scope_checked":True,
                             "causal_claims_checked":False}})
    return {"answer":answer,"missing":missing,"evidence_ids":evidence,"tool_events":events,"rows":rows,
            "blocks":selected,"context":tools.context,"segment":data["segment"],"as_of":data["as_of"],
            "currency":data["currency"],"dataset_version":version,"mode":mode,"model_calls":counts["attempted"],
            "model_usage":counts,"fallback_reason":fallback,"review_required":bool(missing),
            "latency_ms":round((time.monotonic()-start)*1000)}
