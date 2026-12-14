"use client";
import {Calculator} from "lucide-react";
import {useState} from "react";
import {api,fmt,label,Workspace,workUrl} from "./data";
import {ErrorBanner} from "./ui";

type Experiment={status:string;question:string;hypothesis:string;control:string;variant:string;held_fixed:string[];primary:string;sample_per_arm:number|null;budget:string|null;duration_days:number|null;success:string;stopping:string;assumptions:string[]};
export function Experiments({workspace}:{workspace:Workspace}) {
 const [form,setForm]=useState({question:"Does an earlier product demonstration improve conversion?",change:"the opening product shot",baseline:".05",minimum_effect:".02",unit_cost:"2",daily_capacity:"500",reporting_days:"3",available_days:"14",budget:workspace.goals.remaining_budget??""});
 const [result,setResult]=useState<Experiment|null>(null);
 const [error,setError]=useState("");
 const [busy,setBusy]=useState(false);
 async function submit(e:React.FormEvent) {
  e.preventDefault();setBusy(true);setError("");
  try{setResult(await api<Experiment>(workUrl(workspace.id)+"/experiments/design",{method:"POST",
     body:JSON.stringify(Object.fromEntries(Object.entries(form).map(([k,v])=>[k,v||null])))}));}
  catch(e){setError((e as Error).message);}finally{setBusy(false);}
 }
 const fields=[["question","Research question"],["change","Single variable to change"],["baseline","Baseline conversion rate (0–1)"],["minimum_effect","Minimum detectable change (0–1)"],["unit_cost","Cost per participant"],["daily_capacity","Daily participant capacity"],["reporting_days","Reporting delay (days)"],["available_days","Result deadline (days from now)"],["budget","Available test budget"]] as const;
 return <div className="stack">{error&&<ErrorBanner message={error}/>}<form className="panel" onSubmit={submit}>
 <div className="panel-heading"><div><h2>Design a controlled test</h2><p>Estimate sample, cost and reporting time for two randomized arms.</p></div></div>
 <div className="padded stack"><div className="field-grid">{fields.map(([key,title])=><label className="field" key={key}>{title}<input value={form[key]} type={key==="change"||key==="question"?"text":"number"} min={0} step="any" onChange={e=>setForm({...form,[key]:e.target.value})}/></label>)}</div><div className="button-row"><button className="button primary" disabled={busy}><Calculator size={16}/> Check feasibility</button></div></div>
 </form>{result&&<section className="panel"><div className="panel-heading"><div><h2>Proposed experiment</h2><p>{result.hypothesis}</p></div><span className={"pill "+(result.status==="feasible"?"green":"amber")}>{label(result.status)}</span></div><div className="padded stack"><div className="scenario-summary"><div><span>Participants per arm</span><strong>{fmt(result.sample_per_arm)}</strong></div><div><span>Estimated test budget</span><strong>{fmt(result.budget,workspace.profile.currency)}</strong></div><div><span>Days to settled result</span><strong>{fmt(result.duration_days)}</strong></div></div><p><b>Control</b> · {result.control}<br/><b>Variant</b> · {result.variant}</p><p><b>Hold fixed</b> · {result.held_fixed.join(", ")}</p><p><b>Success</b> · {result.success}</p><p><b>Stopping</b> · {result.stopping}</p></div></section>}</div>;
}
