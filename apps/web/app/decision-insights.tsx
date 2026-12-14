"use client";
import {useEffect,useState} from "react";
import Link from "next/link";
import {ArrowRight,ShieldCheck} from "lucide-react";
import {Analysis,api,fmt,label,Verdict,Workspace,workUrl} from "./data";
import {ErrorBanner} from "./ui";

export function ManagementBrief({data}:{data:Analysis}) {
 const top=[...data.recommendations].filter(r=>r.kind==="pause"||r.kind==="reduce")
      .sort((a,b)=>(b.financial_exposure??0)-(a.financial_exposure??0))[0];
 return <section className="decision-brief" aria-label="Budget decision">
   <ShieldCheck size={19}/>
   <div><b>{top?"Review "+top.campaign+" first":"No immediate reduction in this segment"}</b>
    <p>{top?top.financial_exposure!=null?"Observed distance to target · "+fmt(top.financial_exposure,data.currency)+". "+top.reasons[0]:top.reasons[0]:"Check the campaign evidence and available budget before approving changes."}</p></div>
   <Link href={top?"/recommendations#campaign-"+top.campaign_key:"/recommendations"} className="button small">Review evidence <ArrowRight size={15}/></Link>
 </section>;
}

type Report={
 checks:Record<string,Verdict>;run_count:number;fallbacks:number;attempts:number;accepted:number;rejected:number;contributions:number;
 average_latency_ms:number|null;average_cost_usd:string|null;metered_usd:string;unmetered_attempts:number;accepted_reviews:number;assessed_reviews:number;
 unsupported_claim_oracle:Verdict;extraction_accuracy:Verdict
};
export function EvaluationReport({workspace,analysis}:{workspace:Workspace;analysis:Analysis}) {
 const [report,setReport]=useState<Report|null>(null);
 const [error,setError]=useState("");
 useEffect(()=>{let active=true;const query=analysis.segment?"?segment="+encodeURIComponent(analysis.segment):"";
  api<Report>(workUrl(workspace.id)+"/evaluation-summary"+query).then(data=>{if(active){setReport(data);setError("");}}).catch(e=>{if(active)setError(e.message)});
  return()=>{active=false;};
 },[workspace.id,analysis.segment]);
 const checks={...(report?.checks??analysis.evaluation)};
 if(report) {
  checks["semantic_extraction_accuracy"]={...report.extraction_accuracy,detail:"No annotated production reference labels are available."};
  checks["unsupported_claim_oracle"]={...report.unsupported_claim_oracle,detail:"Tool views are grounded, but general answer entailment has no labelled production oracle."};
 }
 return <div className="stack">{error&&<ErrorBanner message={error}/>}
  <section className="panel"><div className="panel-heading"><div><h2>Independent checks</h2><p>Current reporting segment · executed properties and coverage gaps</p></div><ShieldCheck size={19}/></div>
  <div className="table-scroll"><table><thead><tr><th>Check</th><th>Execution</th><th>Verdict</th><th>Coverage</th></tr></thead><tbody>{Object.entries(checks).map(([key,item])=><tr key={key}><td>{label(key)}</td><td>{item.executed?"Executed":"Outside coverage"}</td><td><span className={"pill "+(item.status==="verified_correct"?"green":item.status==="verified_violation"?"amber":"gray")}>{label(item.status)}</span></td><td>{item.detail}</td></tr>)}</tbody></table></div></section>
  <section className="panel"><div className="panel-heading"><div><h2>Investigation and review activity</h2><p>Up to 100 workspace investigations · actual activity only</p></div></div>
  <div className="padded stack"><div className="mini-metrics"><div><span>Investigations</span><b>{report?.run_count??"—"}</b></div><div><span>Provider attempts</span><b>{report?.attempts??"—"}</b></div><div><span>Accepted provider tool calls</span><b>{report?.accepted??"—"}</b></div><div><span>Provider fallbacks</span><b>{report?.fallbacks??"—"}</b></div></div>
  {report&&<ul className="plain-list"><li>{report.rejected} rejected model steps · {report.contributions} selected tool types beyond the offline route</li>
   <li>Metered cost USD {report.metered_usd} · {report.unmetered_attempts} unmetered attempts</li>
   <li>Mean metered cost per investigation {report.average_cost_usd===null?"—":"USD "+Number(report.average_cost_usd).toFixed(6)} · Mean latency {report.average_latency_ms===null?"—":report.average_latency_ms+" ms"}</li>
   <li>{report.accepted_reviews} accepted decisions out of {report.assessed_reviews} decided recommendations · observed outcomes in <Link href="/recommendation-history">decision history</Link></li></ul>}</div></section>
 </div>;
}
