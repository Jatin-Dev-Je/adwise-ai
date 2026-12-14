"use client";
import {ArrowDownToLine,ArrowUpRight,CalendarCheck,ShieldCheck} from "lucide-react";
import Link from "next/link";
import {useEffect,useState} from "react";
import {Analysis,api,fmt,label,metric,query,Recommendation,Workspace,workUrl} from "./data";
import {ActionPill,Empty,ErrorBanner} from "./ui";

type History={id:string;created_at:string;decision:string;snapshot:{recommendation:Recommendation;dataset_version:number};
 details:{reason?:string;amount?:string|null;implemented_on?:string;external_conditions?:string;expected?:{outcomes:number;amount_funded:string;assumptions:string[]}};
 followup?:{status:string;covered_days:number[];metrics:Record<string,{before:number|null;after:number|null}>;interpretation:string}};
type Draft={amount:string;reason:string;date:string;external:string};

export function RecommendationReview({items,workspace,data,days,changed}:{items:Recommendation[];workspace:Workspace;data:Analysis;days:number;changed:()=>void}) {
 const [error,setError]=useState("");
 const [notice,setNotice]=useState("");
 const [pending,setPending]=useState("");
 const [draft,setDraft]=useState<Record<string,Draft>>({});
 const basename=workUrl(workspace.id);
 useEffect(()=>{
  const id=window.location.hash.slice(1);
  if(id.startsWith("campaign-"))document.getElementById(id)?.scrollIntoView({block:"start"});
 },[items]);
 function edit(item:Recommendation,field:keyof Draft,value:string){
  setDraft(state=>({...state,[item.id]:{...(state[item.id]??{amount:"",reason:"",date:"",external:""}),[field]:value}}));
 }
 async function review(item:Recommendation,decision:string) {
  setPending(item.id);setError("");setNotice("");
  const value=draft[item.id];
  try {
   await api(basename+"/recommendations/"+item.id+query(data.segment,days),{method:"PUT",body:JSON.stringify({
    decision,reason:value?.reason??"",amount:value?.amount||null,implemented_on:decision==="implemented"?value?.date||null:null,
    external_conditions:value?.external??""
   })});
   setNotice(decision==="implemented"?"External implementation recorded.":"Manager decision saved.");
   changed();
  }catch(e){setError((e as Error).message);}finally{setPending("");}
 }
 return <div className="stack">{error&&<ErrorBanner message={error}/>}
  {notice&&<div className="inline-alert success" role="status">{notice}</div>}
  <div className="review-overview"><ShieldCheck size={19}/><div><strong>{items.length} campaign reviews</strong><span>Decisions are recorded in this workspace. Mark externally implemented actions to compare subsequent reporting.</span></div><Link className="button small" href="/recommendation-history">Decision history <ArrowUpRight size={15}/></Link></div>
  {items.length?items.map(item=><section id={"campaign-"+item.campaign_key} className="panel" key={item.id}>
   <div className="panel-heading"><div><h2>{item.campaign}</h2><p>{item.platform} · {item.decision==="review"?"Saved for review":item.decision?label(item.decision):"Awaiting manager review"}</p></div><ActionPill kind={item.kind}/></div>
   <div className="padded stack compact-stack"><p><b>{item.action??item.reasons[0]}</b></p><ul className="plain-list">{item.reasons.map(reason=><li key={reason}>{reason}</li>)}</ul>
   <div className="mini-metrics">{["spend","outcomes","cpa","roas"].map(key=><div key={key}><span>{label(key)}</span><b>{metric(item.metrics[key]?.value,item.metrics[key]?.unit??"",data.currency)}</b></div>)}</div>
   <div className="evidence-panel"><div><span>Evidence strength</span><strong>{label(item.confidence??"review required")}</strong></div><div><span>Distance to a configured cost target</span><strong>{fmt(item.financial_exposure,data.currency)}</strong></div><div><span>Reporting period</span><strong>{item.period?.filter(Boolean).join(" to ")||"Unavailable"}</strong></div></div>
   <details><summary>Evidence, risks and success criteria</summary><p>{item.exposure_basis}</p><p>{item.success_criteria}</p>
   <ul>{[...(item.confidence_basis??[]),...(item.risks??[]),...(item.decision_changes??[])].map(text=><li key={text}>{text}</li>)}</ul>
   <div className="button-row">{item.evidence_ids.map(id=><a key={id} href={"/api"+basename+"/imports/"+id+"/original"} className="button small"><ArrowDownToLine size={13}/> Source {id.slice(0,7)}</a>)}</div></details>
   <details><summary>Record an amount, reason or implementation date</summary><div className="field-grid compact-review">
    <label className="field">Manager-adjusted amount<input type="number" min={0} step=".01" value={draft[item.id]?.amount??""} onChange={e=>edit(item,"amount",e.target.value)}/></label>
    <label className="field">Decision reason<input value={draft[item.id]?.reason??""} maxLength={500} onChange={e=>edit(item,"reason",e.target.value)}/></label>
    <label className="field">Implemented on<input type="date" value={draft[item.id]?.date??""} onChange={e=>edit(item,"date",e.target.value)}/></label>
    <label className="field">External conditions<input value={draft[item.id]?.external??""} maxLength={500} onChange={e=>edit(item,"external",e.target.value)}/></label>
   </div></details>
   <div className="button-row"><button className="button primary" disabled={pending===item.id} onClick={()=>void review(item,"approved")}>Approve</button><button className="button" disabled={pending===item.id} onClick={()=>void review(item,"rejected")}>Reject</button>
    <button className="button" disabled={pending===item.id} onClick={()=>void review(item,"review")}>Save for review</button>
    {item.decision&&<button className="button" disabled={pending===item.id||!draft[item.id]?.date} onClick={()=>void review(item,"implemented")}><CalendarCheck size={15}/> Mark implemented</button>}</div>
   </div></section>):<section className="panel"><Empty title="No recommendations yet" details="Import campaign performance and set business targets to generate a traceable review."/></section>}
  </div>;
}

export function RecommendationHistory({workspace}:{workspace:Workspace}) {
 const [history,setHistory]=useState<History[]>([]);
 const [error,setError]=useState("");
 const [loading,setLoading]=useState(true);
 useEffect(()=>{api<History[]>(workUrl(workspace.id)+"/recommendation-history").then(setHistory).catch(e=>setError(e.message)).finally(()=>setLoading(false));},[workspace.id]);
 return <div className="stack">{error&&<ErrorBanner message={error}/>}
  {history.length?history.map(item=>{const rec=item.snapshot.recommendation;return <section className="panel" key={item.id}><div className="panel-heading"><div><h2>{rec.campaign}</h2><p>Dataset v{item.snapshot.dataset_version} · {item.created_at.slice(0,10)}</p></div><span className="pill green">{label(item.decision)}</span></div><div className="padded stack compact-stack">
   <p>{rec.action??rec.reasons[0]}</p>{item.details.reason&&<p>Manager reason · {item.details.reason}</p>}{item.details.amount!=null&&<p>Manager amount · {fmt(item.details.amount,rec.currency??workspace.profile.currency)}</p>}
   {item.details.implemented_on&&<p>Externally implemented · {item.details.implemented_on}</p>}{item.details.external_conditions&&<p>Conditions recorded · {item.details.external_conditions}</p>}
   {item.details.expected&&<p>Scenario estimate · {fmt(item.details.expected.outcomes)} qualifying outcomes on {fmt(item.details.expected.amount_funded,rec.currency??workspace.profile.currency)}</p>}
   {item.followup&&<div className="callout"><b>{item.followup.status==="observed"?"Settled before-and-after comparison":"Waiting for comparable settled reports"}</b><p>{item.followup.interpretation}</p>
    {item.followup.status==="observed"&&<div className="table-scroll"><table><thead><tr><th>Metric</th><th>Before</th><th>After</th></tr></thead><tbody>{Object.entries(item.followup.metrics).map(([key,v])=><tr key={key}><td>{label(key)}</td><td>{fmt(v.before,key==="spend"||key==="cpa"?rec.currency:undefined)}</td><td>{fmt(v.after,key==="spend"||key==="cpa"?rec.currency:undefined)}</td></tr>)}</tbody></table></div>}</div>}
   <div className="button-row">{rec.evidence_ids.map(id=><a key={id} className="button small" href={"/api"+workUrl(workspace.id)+"/imports/"+id+"/original"}>Original source {id.slice(0,7)}</a>)}</div>
   </div></section>;}):<section className="panel"><Empty title={loading?"Loading decision history…":"No decisions recorded"} details="Approve, reject, or save a campaign recommendation to start tracking decisions." action={<Link className="button" href="/recommendations">Review recommendations</Link>}/></section>}</div>;
}
