"use client";
import Link from "next/link";
import {ArrowDownToLine, ArrowUpRight, Play, Send, Settings2, ShieldCheck, Sparkles} from "lucide-react";
import {useEffect,useState} from "react";
import {api,fmt,label,metric,Workspace,workUrl} from "./data";
import {Empty,ErrorBanner} from "./ui";

type Mode="offline"|"openai"|"ollama";
type AISettingsState={mode:Mode;consent:boolean;budget_usd:string;spent_usd:string;reserved_usd:string;
 providers:Record<string,{status:string;model:string|null}>;usage:{attempts:number;outcomes:Record<string,number>;input_tokens:number;output_tokens:number;reasoning_tokens:number}};
type Block={id:string;tool:string;status:string;evidence_ids:string[];result:Record<string,unknown>};
type Answer={id:string;question:string;answer:string;missing:string[];evidence_ids:string[];mode:string;previous_run_id:string|null;
 segment:string|null;currency:string;as_of:string;dataset_version:number;fallback_reason:string|null;latency_ms:number;
 model_calls:number;model_usage?:Record<string,number>;blocks?:Block[];context?:{period_days?:number};
 rows:{campaign:string;decision:string;reason:string;spend:number|null;cpa:number|null}[];
 tool_events:{tool:string;status:string;parameters:unknown;result:unknown}[]};
const modeLabel:Record<string,string>={local:"Offline analysis",offline:"Offline analysis",openai:"OpenAI",openai_cached:"OpenAI · cached",ollama:"Ollama · local model",ollama_cached:"Ollama · cached"};
const sampleQuestions=["Why has my ROAS changed over the last 14 days?","Which campaigns should I review for wasted spend?","Where is my conversion funnel incomplete?"];
type Change={previous:number|null;current:number|null;unit:string;change_pct:number|null;formula:string};

function InvestigationBlock({block,currency}:{block:Block;currency:string}) {
 const result=block.result;
 const changes=result.changes as Record<string,Change>|undefined;
 const contributors=result.contributors as {key:string;campaign:string;delta_roas:number}[]|undefined;
 const decomposition=result.decomposition as {factor:string;delta_roas:number}[]|undefined;
 const drivers=result.funnel_drivers as {factor:string;delta_roas:number}[]|undefined;
 const allocations=result.allocations as {key:string;name:string;amount:string;expected_orders:number}[]|undefined;
 const assumptions=(result.assumptions??[]) as string[];
 const coverage=result.coverage as {reason?:string;excluded_recent_days?:number}|undefined;
 const campaigns=result.campaigns as {key:string;campaign?:string;name?:string;metrics?:Record<string,number|null>}[]|undefined;
 const missingCounts=result.missing_counts as Record<string,number>|undefined;
 const risks=result.risks as {kind:string;where:string;financial_exposure:number;confidence:string;next_step:string}[]|undefined;
 const diagnostics=result.findings as {title?:string;finding?:string;campaign?:string;missing?:string}[]|undefined;
 const scope=result.status==="insufficient"?"Needs evidence":label(block.status);
 return <section className="investigation-block">
  <div className="evidence-heading"><strong>{label(block.tool)}</strong><span className={"pill "+(block.status==="calculated"?"green":"gray")}>{scope}</span></div>
  {coverage?.reason&&<p className="muted">{coverage.reason}</p>}
  {Boolean(coverage?.excluded_recent_days)&&<p className="muted">{coverage?.excluded_recent_days} recent {coverage?.excluded_recent_days===1?"day omitted because its":"days omitted because their"} reporting coverage was incomplete.</p>}
  {changes&&<div className="table-scroll"><table><thead><tr><th>Metric</th><th>Previous</th><th>Current</th><th>Change</th></tr></thead><tbody>
   {Object.entries(changes).map(([key,row])=><tr key={key}><td title={row.formula}>{label(key)}</td><td>{metric(row.previous,row.unit,currency)}</td><td>{metric(row.current,row.unit,currency)}</td><td>{row.change_pct===null?"—":((row.change_pct>0?"+":"")+row.change_pct.toFixed(1)+"%")}</td></tr>)}
  </tbody></table></div>}
  {decomposition&&decomposition.length>0&&<ul className="plain-list">{decomposition.map(row=><li key={row.factor}>{row.factor} · {row.delta_roas>=0?"+":""}{row.delta_roas.toFixed(2)}× ROAS</li>)}</ul>}
  {drivers&&drivers.length>0&&<details><summary>Link-click and conversion drivers</summary><ul>{drivers.map(x=><li key={x.factor}>{x.factor} · {x.delta_roas.toFixed(3)}×</li>)}</ul></details>}
  {contributors&&contributors.length>0&&<details><summary>Campaign contributions to ROAS</summary><ul>{contributors.map(x=><li key={x.key}>{x.campaign} · {x.delta_roas.toFixed(3)}×</li>)}</ul></details>}
  {campaigns?.some(x=>x.metrics)&&<div className="table-scroll"><table><thead><tr><th>Campaign</th><th>Spend</th><th>Outcomes</th><th>ROAS</th></tr></thead><tbody>{campaigns.filter(x=>x.metrics).map(x=><tr key={x.key}><td>{x.campaign??x.name}</td><td>{fmt(x.metrics?.spend,currency)}</td><td>{fmt(x.metrics?.outcomes)}</td><td>{metric(x.metrics?.roas,"multiple",currency)}</td></tr>)}</tbody></table></div>}
  {allocations&&allocations.length>0&&<div className="table-scroll"><table><thead><tr><th>Campaign</th><th>Scenario spend</th><th>Expected outcomes</th></tr></thead><tbody>{allocations.map(x=><tr key={x.key}><td>{x.name}</td><td>{fmt(x.amount,currency)}</td><td>{fmt(x.expected_orders)}</td></tr>)}</tbody></table></div>}
  {typeof result.link_conversion_ratio==="number"&&<p>Link clicks {fmt(result.link_clicks as number)} · Outcomes {fmt(result.outcomes as number)} · Link conversion ratio {(result.link_conversion_ratio*100).toFixed(2)}%</p>}
  {risks&&risks.length>0&&<details><summary>Spend and contribution signals</summary><ul>{risks.map((x,i)=><li key={i}>{x.where} · {label(x.kind)} · {fmt(x.financial_exposure,currency)}. {x.confidence}. {x.next_step}</li>)}</ul></details>}
  {diagnostics&&diagnostics.length>0&&<ul className="plain-list">{diagnostics.slice(0,6).map((x,i)=><li key={i}>{x.title??((x.campaign??"")+" · "+x.finding)} {x.missing&&<small>{x.missing}</small>}</li>)}</ul>}
  {missingCounts&&Object.values(missingCounts).some(x=>x>0)&&<details><summary>Incomplete input fields</summary><ul>{Object.entries(missingCounts).filter(([,value])=>value>0).map(([field,value])=><li key={field}>{label(field)} · absent in {value} {value===1?"row":"rows"}</li>)}</ul></details>}
  {assumptions.length>0&&<details><summary>Assumptions and interpretation</summary><ul>{assumptions.map(x=><li key={x}>{x}</li>)}</ul></details>}
 </section>;
}

export function Analyst({workspace,segment}:{workspace:Workspace;segment:string|null}) {
 const base=workUrl(workspace.id)+"/analyst";
 const [question,setQuestion]=useState("");
 const [answers,setAnswers]=useState<Answer[]>([]);
 const [last,setLast]=useState<string|null>(null);
 const [busy,setBusy]=useState(false);
 const [error,setError]=useState("");
 const [settings,setSettings]=useState<AISettingsState|null>(null);
 const current=answers.find(item=>item.id===last);
 useEffect(()=>{
  let active=true;
  api<Answer[]>(base).then(result=>{if(active){setAnswers(result);setLast(result.find(item=>item.segment===segment && item.dataset_version===workspace.dataset_version)?.id??null);}})
    .catch(e=>{if(active)setError(e.message)});
  api<AISettingsState>(workUrl(workspace.id)+"/ai-settings").then(x=>{if(active)setSettings(x)}).catch(()=>{});
  return()=>{active=false};
 },[base,segment,workspace.id,workspace.dataset_version]);

 async function submit(event:React.FormEvent) {
  event.preventDefault();
  if(question.trim().length<3||busy)return;
  setBusy(true);setError("");
  try{
   const result=await api<Answer>(base,{method:"POST",body:JSON.stringify({question,segment,previous_run_id:last})});
   setAnswers(items=>[result,...items]);setLast(result.id);setQuestion("");
  }catch(e){setError((e as Error).message);}finally{setBusy(false);}
 }
 const history:Answer[]=[];
 let pointer=last;
 while(pointer&&history.length<8){
  const item=answers.find(answer=>answer.id===pointer);
  if(!item || history.some(x=>x.id===item.id))break;
  history.unshift(item);pointer=item.previous_run_id;
 }
 return <div className="stack">{error&&<ErrorBanner message={error}/>}
 <div className="analyst-grid"><div className="stack analyst-main">
  <section className="panel"><div className="panel-heading"><div><h2>Run an investigation</h2><p>Check performance, trace a change, or compare a budget move.</p></div><span className="pill green"><ShieldCheck size={13}/>{modeLabel[settings?.mode??"offline"]}</span></div>
  <div className="padded stack compact-stack">
   {!current&&<div className="investigation-prompts">{sampleQuestions.map(text=><button type="button" key={text} onClick={()=>setQuestion(text)}><Play size={13}/>{text}</button>)}</div>}
   <form className="analyst-compose" onSubmit={submit}><label className="field">{current?"Follow-up question":"Question"}<textarea aria-label="Analyst question" maxLength={500} value={question} onChange={e=>setQuestion(e.target.value)} placeholder={current?"Which campaign contributed most to the change?":"Ask about spend, efficiency, or reporting trends"}/></label><button className="button primary" disabled={busy}><Send size={15}/>{busy?"Investigating…":"Ask analyst"}</button></form>
  </div></section>
  {[...history].reverse().map(item=><section key={item.id} className="panel"><div className="panel-heading"><div><h2>{item.question}</h2><p>Evidence cutoff {item.as_of??"unrecorded"} · {modeLabel[item.mode]??item.mode}</p></div><span className="pill gray">{item.model_calls} provider {item.model_calls===1?"call":"calls"}</span></div>
  <div className="padded stack compact-stack"><p className="answer">{item.answer}</p>
   {item.fallback_reason&&<p className="callout">Provider unavailable for this answer. Offline evidence tools completed the investigation where possible.</p>}
   {item.missing.length>0&&<ul className="plain-list">{item.missing.map(x=><li key={x}>{x}</li>)}</ul>}
   {item.rows?.length>0&&<div className="table-scroll"><table><thead><tr><th>Campaign</th><th>Decision</th><th>Spend</th><th>CPA</th></tr></thead><tbody>{item.rows.map((row,index)=><tr key={row.campaign+index}><td title={row.reason}>{row.campaign}</td><td>{label(row.decision)}</td><td>{fmt(row.spend,item.currency??workspace.profile.currency)}</td><td>{fmt(row.cpa,item.currency??workspace.profile.currency)}</td></tr>)}</tbody></table></div>}
   {item.blocks?.map(block=><InvestigationBlock key={block.id} block={block} currency={item.currency??workspace.profile.currency}/>)}
   <div className="button-row">{item.evidence_ids.map(id=><a key={id} href={"/api"+workUrl(workspace.id)+"/imports/"+id+"/original"} className="button small"><ArrowDownToLine size={13}/> Source {id.slice(0,7)}</a>)}</div>
   <details><summary>Tool trace</summary><ol className="tool-list">{item.tool_events.map((tool,index)=><li key={index}>{label(tool.tool)} · {tool.status}</li>)}</ol></details>
  </div></section>)}
 </div><aside className="stack analyst-side">
  <section className="panel"><div className="panel-heading"><div><h2>Investigation context</h2><p>{workspace.profile.name}</p></div><Sparkles size={16}/></div><div className="padded stack compact-stack">
  <div className="context-line"><span>Objective</span><b>{label(workspace.profile.objective)}</b></div><div className="context-line"><span>Currency</span><b>{current?.currency??workspace.profile.currency}</b></div>
  <div className="context-line"><span>Comparison</span><b>{current?.context?.period_days?current.context.period_days+"-day periods":"From question"}</b></div>
  <button className="button" type="button" onClick={()=>{setLast(null);setQuestion("");setError("");}}>New investigation</button>
  <Link href="/ai-settings" className="button"><Settings2 size={15}/> AI settings <ArrowUpRight size={13}/></Link></div></section>
  {answers.length>0&&<section className="panel"><div className="panel-heading"><div><h2>Recent questions</h2><p>Restore context from this reporting segment.</p></div></div><div className="padded"><div className="history-list">{answers.filter(item=>item.segment===segment&&item.dataset_version===workspace.dataset_version).slice(0,6).map(item=><button className={last===item.id?"selected":""} key={item.id} onClick={()=>setLast(item.id)}>{item.question}</button>)}</div></div></section>}
 </aside></div></div>;
}

export function AISettings({workspace}:{workspace:Workspace}) {
 const base=workUrl(workspace.id)+"/ai-settings";
 const [data,setData]=useState<AISettingsState|null>(null);
 const [mode,setMode]=useState<Mode>("offline"),[consent,setConsent]=useState(false),[budget,setBudget]=useState("0");
 const [busy,setBusy]=useState(false),[error,setError]=useState(""),[saved,setSaved]=useState(false);
 useEffect(()=>{api<AISettingsState>(base).then(result=>{setMode(result.mode);setConsent(result.consent);setBudget(String(Number(result.budget_usd)));setData(result);}).catch(e=>setError(e.message));},[base]);
 async function submit(e:React.FormEvent){e.preventDefault();setBusy(true);setError("");setSaved(false);
  try{const result=await api<AISettingsState>(base,{method:"PUT",body:JSON.stringify({mode,consent,budget_usd:budget||"0"})});setData(result);setSaved(true);}
  catch(e){setError((e as Error).message);}finally{setBusy(false);}
 }
 return <div className="stack">{error&&<ErrorBanner message={error}/>}
 {saved&&<div className="inline-alert success" role="status">AI settings saved.</div>}
 <form className="panel" onSubmit={submit}><div className="panel-heading"><div><h2>Analyst provider</h2><p>Provider credentials are configured on the server.</p></div><ShieldCheck size={17}/></div>
 <div className="padded stack compact-stack"><div className="field-grid"><label className="field">Provider<select value={mode} onChange={e=>setMode(e.target.value as Mode)}><option value="offline">Offline analysis</option><option value="ollama">Ollama</option><option value="openai">OpenAI</option></select></label>
 <label className="field">Cumulative budget (USD)<input min={0} step=".01" type="number" value={budget} onChange={e=>setBudget(e.target.value)}/></label></div>
 <label className="check"><input checked={consent} type="checkbox" onChange={e=>setConsent(e.target.checked)}/> Allow OpenAI to receive questions and the selected workspace evidence needed to answer them.</label>
 <p className="muted text-sm">Ollama uses a local loopback server. OpenAI also requires a server-side enable flag, a configured model and verified token prices. The app checks reservations before sending a request.</p>
 <button className="button primary self-start" disabled={busy||!data}>Save AI settings</button></div></form>
 <div className="overview-grid"><section className="panel"><div className="panel-heading"><div><h2>Provider status</h2><p>Configuration and recorded responses</p></div></div><div className="padded stack compact-stack">
 {data&&Object.entries(data.providers).map(([name,state])=><div className="context-line" key={name}><span>{modeLabel[name]} {state.model&&" · "+state.model}</span><b>{label(state.status)}</b></div>)}</div></section>
 <section className="panel"><div className="panel-heading"><div><h2>Workspace usage</h2><p>Cumulative provider reservations and metering</p></div></div><div className="padded stack compact-stack">
 <div className="context-line"><span>Metered (USD)</span><b>{data?.spent_usd??"—"}</b></div><div className="context-line"><span>Reserved (USD)</span><b>{data?.reserved_usd??"—"}</b></div>
 <div className="context-line"><span>API attempts</span><b>{fmt(data?.usage.attempts)}</b></div><div className="context-line"><span>Tokens in / out</span><b>{data?.usage.input_tokens??0} / {data?.usage.output_tokens??0}</b></div></div></section></div></div>;
}
