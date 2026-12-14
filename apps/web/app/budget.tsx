"use client";
import {Calculator, Download, GitCompareArrows, Save, ShieldCheck} from "lucide-react";
import {useEffect,useState} from "react";
import {Analysis,api,fmt,Plan,PlanInputs,PortfolioRules,Scenario,Workspace,workUrl} from "./data";
import {Empty,ErrorBanner} from "./ui";

export function Budget({workspace,data}:{workspace:Workspace;data:Analysis}) {
  const base=workUrl(workspace.id);
  const [inputs,setInputs]=useState<PlanInputs>({budget:workspace.goals.remaining_budget??"0",segment:data.segment,
    max_increase_pct:workspace.goals.maximum_increase_pct,target_cpa:null,target_roas:null,minimum_orders:0,
    contribution_margin:null,experiment_reserve:"0",preset:"balanced"});
  const [result,setResult]=useState<Plan|null>(null);
  const [saved,setSaved]=useState<Scenario[]>([]);
  const [comparison,setComparison]=useState<Scenario|null>(null);
  const [error,setError]=useState("");
  const [busy,setBusy]=useState(true);
  const [name,setName]=useState("");
  useEffect(()=>{api<Scenario[]>(base+"/scenarios").then(setSaved).catch(e=>setError(e.message));},[base]);
  useEffect(()=>{
    const abort=new AbortController();
    setBusy(true);
    const timer=setTimeout(()=>{
      if(inputs.budget===""){setBusy(false);setResult(null);return;}
      setBusy(true);setError("");
      api<Plan>(base+"/plan",{method:"POST",body:JSON.stringify({...inputs,segment:data.segment}),signal:abort.signal}).then(value=>setResult(value))
      .catch(e=>{if(!abort.signal.aborted){setError(e.message);setResult(null);}})
      .finally(()=>{if(!abort.signal.aborted)setBusy(false);});
    },260);
    return ()=>{clearTimeout(timer);abort.abort();};
  },[inputs,base,data.segment]);

  async function save() {
    try {
      await api(base+"/scenarios",{method:"POST",body:JSON.stringify({name:name.trim()||inputs.preset+" scenario",plan:{...inputs,segment:data.segment}})});
      setSaved(await api(base+"/scenarios"));setName("");
    }catch(e){setError((e as Error).message);}
  }
  const increase=(value:number)=>setInputs(prev=>({...prev,max_increase_pct:value}));
  const portfolio:PortfolioRules=inputs.portfolio??{minimum_spend:{},shared_caps:[],packages:[],minimum_roas:null,maximum_cpa:null};
  function applyPortfolio(value:PortfolioRules) {
    const active=Boolean(value.minimum_roas||value.maximum_cpa||Object.keys(value.minimum_spend).length||value.shared_caps.length||value.packages.length);
    setInputs(prev=>({...prev,portfolio:active?value:null}));
  }
  const moneyFields:[keyof Pick<PlanInputs,"budget"|"target_cpa"|"target_roas"|"experiment_reserve"|"contribution_margin">,string,string][]=[
    ["budget","Incremental budget",workspace.profile.currency],["target_cpa","Scenario CPA ceiling",workspace.profile.currency],
    ["target_roas","Scenario ROAS floor","×"],["experiment_reserve","Experiment reserve",workspace.profile.currency],
    ["contribution_margin","Contribution margin","0–1"]
  ];
  const exportPlan=()=>{
    if(!result)return;
    const safe=(value:string)=>'"'+(/^[=+\-@\t\r\n]/.test(value.trimStart())?"'":"")+value.replaceAll('"','""')+'"';
    const lines=["campaign,platform,currency,proposed_amount,expected_outcomes",...result.allocations.map(item=>[item.name,item.platform,result.currency,item.amount,String(item.expected_orders)].map(safe).join(","))];
    const url=URL.createObjectURL(new Blob([lines.join("\r\n")],{type:"text/csv"}));
    const anchor=document.createElement("a");anchor.href=url;anchor.download="adwise-budget-scenario.csv";anchor.click();setTimeout(()=>URL.revokeObjectURL(url),1000);
  };
  return <div className="stack">
   {error&&<ErrorBanner message={error}/>}
   <div className="planner-grid"><section className="panel">
    <div className="panel-heading"><div><h2>Scenario inputs</h2><p>Changes are calculated against your workspace limits.</p></div><Calculator size={18} className="muted"/></div>
    <div className="padded stack compact-stack"><div className="segmented wrap">{(["conservative","balanced","growth","custom"] as const).map(mode=><button key={mode} onClick={()=>setInputs({...inputs,preset:mode})} className={inputs.preset===mode?"chosen":""}>{mode[0].toUpperCase()+mode.slice(1)}</button>)}</div>
     {moneyFields.map(([key,label,unit])=><label className="field" key={key}>{label}<div className="input-unit"><span>{unit}</span><input type="number" min={0} step={key==="contribution_margin"?"0.01":"any"} max={key==="contribution_margin"?1:undefined} value={inputs[key]??""} placeholder="Workspace default" onChange={e=>setInputs({...inputs,[key]:e.target.value||(key==="budget"?"":key==="experiment_reserve"?"0":null)})}/></div></label>)}
     <label className="field">Minimum expected outcomes<input type="number" min={0} value={inputs.minimum_orders} onChange={e=>setInputs({...inputs,minimum_orders:Number(e.target.value)})}/></label>
     <label className="field">Maximum spend increase <strong>{inputs.max_increase_pct}%</strong><input type="range" min={0} max={workspace.goals.maximum_increase_pct} value={inputs.max_increase_pct??0} onChange={e=>increase(Number(e.target.value))}/></label>
     <details><summary>Portfolio rules</summary><div className="stack compact-stack compact-review">
       <label className="field">Pooled ROAS floor<input type="number" min={0} step=".01" value={portfolio.minimum_roas??""} onChange={e=>applyPortfolio({...portfolio,minimum_roas:e.target.value||null})}/></label>
       <label className="field">Pooled CPA ceiling<input type="number" min={0} step=".01" value={portfolio.maximum_cpa??""} onChange={e=>applyPortfolio({...portfolio,maximum_cpa:e.target.value||null})}/></label>
       <label className="field">Shared cap for this reporting segment<input type="number" min={0} step=".01" value={portfolio.shared_caps[0]?.limit??""} onChange={e=>applyPortfolio({...portfolio,shared_caps:e.target.value?[{name:"Selected segment",campaigns:data.campaigns.map(c=>c.key),limit:e.target.value}]:[]})}/></label>
       {data.campaigns.slice(0,8).map(c=><label className="field" key={c.key}>{c.name} minimum if funded<input type="number" min={0} step=".01" value={portfolio.minimum_spend[c.key]??""} onChange={e=>{const minimum={...portfolio.minimum_spend};if(e.target.value)minimum[c.key]=e.target.value;else delete minimum[c.key];applyPortfolio({...portfolio,minimum_spend:minimum});}}/></label>)}
     </div></details>
    </div></section>
    <section className="panel"><div className="panel-heading"><div><h2>Estimated impact</h2><p>{busy?"Calculating scenario…":"Conditional forecast using recent evidence"}</p></div>{result&&<span className={"pill "+(result.status==="feasible"?"green":"amber")}>{result.status==="feasible"?"Feasible scenario":"Hold budget"}</span>}</div>
    {result?<div className="padded stack">
      <div className="scenario-summary"><div><span>Proposed spend</span><strong data-testid="proposed-spend">{fmt(result.funded,result.currency)}</strong></div><div><span>Unallocated cash</span><strong>{fmt(result.unallocated,result.currency)}</strong></div><div><span>Estimated outcomes</span><strong>{fmt(result.expected_orders)}</strong></div></div>
      <div className="plan-bar" aria-label="Proportion of budget allocated"><div style={{width:(Number(result.budget)?100*Number(result.funded)/Number(result.budget):0)+"%"}}/></div>
      {result.diagnostics.map(x=><p className="callout" key={x}>{x}</p>)}
      <div className="table-scroll"><table><thead><tr><th>Campaign</th><th>Historical spend</th><th>Increment</th><th>Est. CPA</th></tr></thead><tbody>
      {result.allocations.map(item=><tr key={item.key}><td><b>{item.name}</b>{item.binding.length>0&&<small className="cell-note">{item.binding.join(" · ")}</small>}</td><td>{fmt(item.historical_spend,result.currency)}</td><td>{fmt(item.amount,result.currency)}</td><td>{fmt(item.expected_cpa,result.currency)}</td></tr>)}
      </tbody></table></div>
      {result.sensitivity&&<p className="callout">Sensitivity · {fmt(result.sensitivity.expected_outcomes_low)}–{fmt(result.sensitivity.expected_outcomes_high)} expected outcomes. {result.sensitivity.assumption}</p>}
      <p className="muted text-sm">Estimated revenue {fmt(result.expected_revenue,result.currency)} · Estimated contribution {fmt(result.contribution,result.currency)}</p>
      {result.excluded.length>0&&<details><summary>Excluded campaigns and binding requirements</summary><ul>{result.excluded.map(item=><li key={item.key}><b>{item.name}</b> — {item.reasons[0]}</li>)}</ul></details>}
      <details><summary>Assumptions and verification</summary><ul>{result.assumptions.map(x=><li key={x}>{x}</li>)}</ul><p><ShieldCheck size={14}/> Recorded checks include cash conservation, eligibility and currency.</p></details>
      <div className="button-row"><input aria-label="Scenario name" placeholder="Scenario name" value={name} onChange={e=>setName(e.target.value)}/><button className="button primary" disabled={busy} onClick={()=>void save()}><Save size={15}/> Save scenario</button><button className="button" onClick={exportPlan} disabled={busy}><Download size={15}/> Export</button></div>
    </div>:<Empty title={busy?"Building scenario":"No scenario yet"} details="Enter a budget to run a forecast against the selected reporting segment."/>}
   </section></div>
   <section className="panel"><div className="panel-heading"><div><h2>Saved scenarios</h2><p>Compare a saved plan with current inputs.</p></div><GitCompareArrows size={18} className="muted"/></div>
    {saved.length?<div className="padded stack">{saved.map(item=><div className="saved-scenario" key={item.id}><div><b>{item.name}</b><small> Dataset v{item.dataset_version} · {fmt(item.result.funded,item.result.currency)} proposed</small></div><div className="button-row"><button className="button small" onClick={()=>{setInputs(item.inputs);setName(item.name+" copy");}}>Duplicate inputs</button><button className="button small" onClick={()=>setComparison(item)}>Compare</button></div></div>)}
    {comparison&&result&&<div className="callout">Compared with <b>{comparison.name}</b> · Proposed spend {fmt(Number(result.funded)-Number(comparison.result.funded),result.currency)} · Estimated outcome change {fmt(result.expected_orders-comparison.result.expected_orders)} <button className="button small" onClick={()=>setComparison(null)}>Clear</button></div>}</div>:<Empty title="No saved scenarios" details="Save a budget plan to compare assumptions later."/>}
   </section>
  </div>;
}
