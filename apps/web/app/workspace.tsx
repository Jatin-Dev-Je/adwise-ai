"use client";

import Link from "next/link";
import {usePathname,useRouter} from "next/navigation";
import {useEffect,useRef,useState} from "react";
import {Activity, ArrowDownToLine, ArrowLeft, ArrowRight, BarChart3, CalendarDays, ChartNoAxesCombined, ChevronDown, CircleHelp, ClipboardList, Database, FlaskConical, Image, LayoutDashboard, Menu, Plus, Settings2, ShieldCheck, SlidersHorizontal, Sparkles, Target, TrendingUp, Upload, Wallet, Coins, BadgeCheck, AppWindow, Building2} from "lucide-react";
import {Analysis,api,fmt,label,metric,platformName,query,shortDate,Workspace,workUrl} from "./data";
import {BrandMark,CampaignTable,Empty,ErrorBanner,Logo,MetricCard,RecommendationsPreview,TrendChart} from "./ui";
import {Budget} from "./budget";
import {Imports} from "./imports";
import {Settings} from "./settings";
import {Experiments} from "./analysis-tools";
import {Analyst,AISettings} from "./analyst-console";
import {CreativeLibrary} from "./creatives";
import {RecommendationHistory,RecommendationReview} from "./recommendation-review";
import {EvaluationReport,ManagementBrief} from "./decision-insights";
import {Welcome} from "./welcome";
import {DemoVideo} from "./demo-video";

const workspaceNav = [
 {href:"/",name:"Overview",icon:LayoutDashboard},
 {href:"/campaigns",name:"Campaigns",icon:ChartNoAxesCombined},
 {href:"/recommendations",name:"Recommendations",icon:Sparkles},
 {href:"/budget",name:"Budget planner",icon:BarChart3},
 {href:"/creatives",name:"Creative intelligence",icon:Image},
 {href:"/experiments",name:"Experiments",icon:FlaskConical},
 {href:"/analyst",name:"AI analyst",icon:Activity},
];
const managementNav = [
 {href:"/reports",name:"Reports",icon:ClipboardList},
 {href:"/data",name:"Data sources",icon:Database},
 {href:"/settings",name:"Settings",icon:Settings2},
 {href:"/ai-settings",name:"AI settings",icon:ShieldCheck},
];
const definitions = [
 {key:"spend",title:"Total spend",icon:Wallet,tone:"violet"},
 {key:"revenue",title:"Attributed revenue",icon:Coins,tone:"teal"},
 {key:"roas",title:"Return on ad spend",icon:TrendingUp,tone:"blue"},
 {key:"cpa",title:"Cost per outcome",icon:Target,tone:"amber"},
 {key:"outcomes",title:"Qualifying outcomes",icon:BadgeCheck,tone:"rose"},
];
const pageDescription:Record<string,string>={
 overview:"Monitor campaign efficiency and decide where to invest next.",
 campaigns:"Compare campaign performance within a compatible reporting segment.",
 recommendations:"Review potential actions and trace them back to the underlying records.",
 "recommendation-history":"Track decisions, implementation and subsequent observed results.",
 budget:"Model incremental spend with explicit guardrails and historical evidence.",
 creatives:"Inspect creative reporting and clearance across your imported ad records.",
 experiments:"Plan a controlled comparison with sample, budget and timing constraints.",
 analyst:"Ask questions about the evidence available in this workspace.",
 reports:"Export the current reporting segment for your team.",
 data:"Upload, validate and manage your campaign performance exports.",
 settings:"Manage business context, targets and mandatory guardrails.",
 "ai-settings":"Choose an analyst provider, manage consent and inspect workspace usage.",
 evaluation:"See which independent verification checks ran and what they covered.",
 "new-workspace":"Create a private workspace for your own business data.",
};
let session:Promise<{workspaces:Workspace[]}>|undefined;

export function WorkspaceApp() {
 const path=usePathname();
 const router=useRouter();
 const section=path.split("/")[1]||"overview";
 const [workspaces,setWorkspaces]=useState<Workspace[]>([]);
 const [workspaceId,setId]=useState("");
 const [data,setData]=useState<Analysis|null>(null);
 const [segment,setSegment]=useState<string|null>(null);
 const [days,setDays]=useState(30);
 const [revision,refresh]=useState(0);
 const [error,setError]=useState("");
 const [menu,setMenu]=useState(false);
 const [busy,setBusy]=useState(true);
 const demoRequested=useRef(false);
 useEffect(()=>{
  session??=api("/session",{method:"POST"});
  session.then(({workspaces:items})=>{setWorkspaces(items);const remembered=localStorage.getItem("adwise-workspace");
   const demo=demoRequested.current?items.find(item=>item.demo):undefined;
   if(demo)localStorage.setItem("adwise-workspace",demo.id);
   setId(demo?.id??items.find(item=>item.id===remembered)?.id??items[0]?.id??"");})
   .catch(e=>{session=undefined;setError(e.message);setBusy(false);});
 },[]);
 useEffect(()=>{
  if(!workspaceId)return;
  const controller=new AbortController();
  setBusy(true);
  api<Analysis>(workUrl(workspaceId)+"/analysis"+query(segment,days),{signal:controller.signal})
   .then(value=>{setData(value);setError("");}).catch(e=>{if(!controller.signal.aborted)setError(e.message);})
   .finally(()=>{if(!controller.signal.aborted)setBusy(false);});
  return ()=>controller.abort();
 },[workspaceId,segment,days,revision]);
 useEffect(()=>setMenu(false),[path]);
 useEffect(()=>{
  if(!menu)return;
  const dismiss=(event:KeyboardEvent)=>{if(event.key==="Escape")setMenu(false);};
  window.addEventListener("keydown",dismiss);
  return ()=>window.removeEventListener("keydown",dismiss);
 },[menu]);
 const workspace=workspaces.find(item=>item.id===workspaceId);
 function changeWorkspace(id:string){
  if(id===workspaceId)return;
  setSegment(null);setData(null);setId(id);localStorage.setItem("adwise-workspace",id);
 }
 const updated=(next:Workspace)=>{
  setWorkspaces(items=>[...items.filter(item=>item.id!==next.id),next]);
  if(section==="new-workspace"){changeWorkspace(next.id);router.push("/data");}
  refresh(x=>x+1);
 };
 const reload=()=>{setSegment(null);refresh(x=>x+1);};
 const selected=workspace&&data;
 const pageName=[...workspaceNav,...managementNav].find(item=>item.href===("/"+section)||section==="overview"&&item.href==="/")?.name??(section==="new-workspace"?"New workspace":section==="evaluation"?"Evaluation":section==="recommendation-history"?"Decision history":"Page unavailable");
 const reportHref=workspace?"/api"+workUrl(workspace.id)+"/report.csv"+query(data?.segment??null,days):"";
 const campaignId=path.split("/")[2];
 const campaign=data?.campaigns.find(item=>item.key===campaignId);
 const PageIcon=[...workspaceNav,...managementNav].find(item=>item.href===(section==="overview"?"/":"/"+section))?.icon
  ?? (section==="new-workspace"?Building2:section==="recommendation-history"?ClipboardList:ShieldCheck);
 if(section==="welcome")return <Welcome onDemo={()=>{
  const demo=workspaces.find(item=>item.demo);
  if(demo)changeWorkspace(demo.id);
  else demoRequested.current=true;
 }}/>;
 return <div className="shell">
  <a className="skip-link" href="#main-content">Skip to content</a>
  {menu&&<button className="scrim" onClick={()=>setMenu(false)} aria-label="Close navigation"/>}
  <aside className={"sidebar "+(menu?"open":"")}><Link href="/" className="brand-link" aria-label="Adwise overview"><Logo/></Link>
    <div className="workspace-switch"><span className="workspace-avatar">{workspace?.profile.name.slice(0,1).toUpperCase()??"A"}</span>
    <select aria-label="Switch workspace" value={workspaceId} onChange={e=>e.target.value==="new"?router.push("/new-workspace"):changeWorkspace(e.target.value)}>
      {!workspace&&<option value="">Loading workspace</option>}{workspaces.map(item=><option key={item.id} value={item.id}>{item.profile.name}</option>)}<option value="new">+ New workspace</option>
    </select><ChevronDown size={14} className="switch-chevron"/></div>
    <nav className="sidebar-nav" id="workspace-navigation" aria-label="Workspace pages">
      <p className="nav-heading">Workspace</p>{workspaceNav.map(item=><Link key={item.href} href={item.href} aria-current={section===(item.href==="/"?"overview":item.href.slice(1))?"page":undefined} className={section===(item.href==="/"?"overview":item.href.slice(1))?"active":""}><item.icon size={17}/>{item.name}</Link>)}
      <p className="nav-heading">Manage</p>{managementNav.map(item=><Link key={item.href} href={item.href} aria-current={"/"+section===item.href?"page":undefined} className={"/"+section===item.href?"active":""}><item.icon size={17}/>{item.name}</Link>)}
    </nav>
    <div className="sidebar-bottom"><Link href="/evaluation" aria-current={section==="evaluation"?"page":undefined}><ShieldCheck size={16}/> Evaluation</Link><Link href="/welcome"><AppWindow size={16}/> Product home</Link><div className="workspace-foot"><span className="account-icon">{workspace?.demo?"D":"W"}</span><div><b>{workspace?.demo?"Demo workspace":"Local workspace"}</b><small>{workspace?.demo?"Synthetic advertising data":"Private browser session"}</small></div></div></div>
  </aside>
  <div className="main-shell">
   <header className="topbar"><div className="breadcrumb"><button className="icon-button mobile-menu" aria-label="Open navigation" aria-controls="workspace-navigation" aria-expanded={menu} onClick={()=>setMenu(!menu)}><Menu size={19}/></button><span className="mobile-brand"><BrandMark/></span><span className="crumb-parent">Workspace</span><span className="crumb-divider">/</span><b>{pageName}</b></div>
   <div className="topbar-right">{section==="overview"&&<DemoVideo/>}{section!=="analyst"&&<Link className="button small analyst-shortcut" href="/analyst"><Sparkles size={14}/> Ask analyst</Link>}{workspace?.demo&&<span className="pill demo-pill"><span className="pill-dot"/> Synthetic demo</span>}<Link className="icon-button help-button" href="/evaluation" aria-label="Evaluation and evidence coverage"><CircleHelp size={17}/></Link></div></header>
   <main id="main-content" className="main-content">
    <div className="page-heading"><div className="page-title"><span className="page-icon" aria-hidden="true"><PageIcon size={23} strokeWidth={1.9}/></span><div><h1>{campaign?.name??pageName}</h1><p>{campaign?platformName(campaign.platform)+" · "+campaign.campaign_id:pageDescription[section]}</p></div></div>
    {["overview","campaigns","recommendations","reports","budget","creatives"].includes(section)&&<div className="page-actions">
     {data&&data.segments.length>0&&<label className="toolbar-control"><SlidersHorizontal size={15} aria-hidden="true"/><span className="sr-only">Reporting segment</span><select value={segment??data.segment??""} onChange={e=>setSegment(e.target.value)}>{data.segments.map(item=><option key={item.id} value={item.id}>{platformName(item.platform)} · {item.currency} · {label(item.level)}{data.segments.filter(x=>x.platform===item.platform).length>1?" · "+(item.event||"unknown event")+(item.attribution?" · "+item.attribution:"")+(item.dimensions?" · "+item.dimensions:""):""}</option>)}</select></label>}
     {section!=="budget"&&<label className="toolbar-control period"><CalendarDays size={15}/><span className="sr-only">Reporting period</span><select value={days} onChange={e=>setDays(Number(e.target.value))}><option value={7}>Last 7 days</option><option value={30}>Last 30 days</option><option value={90}>Last 90 days</option></select></label>}
     {section==="overview"&&<Link className="button primary" href="/data"><Upload size={15}/> Import data</Link>}
    </div>}</div>
    {error&&<ErrorBanner message={error}/>}
    {!workspace&&busy&&<div className="loading-card" aria-busy="true">Loading your workspace…</div>}
    {workspace&&section==="data"&&<Imports key={workspace.id} workspace={workspace} changed={reload}/>}
    {workspace&&section==="settings"&&<Settings key={workspace.id} workspace={workspace} onSaved={updated}/>}
    {workspace&&section==="new-workspace"&&<Settings key="new" create workspace={workspace} onSaved={updated}/>}
    {workspace&&data&&section==="analyst"&&<Analyst key={workspace.id} workspace={{...workspace,dataset_version:data.dataset_version}} segment={data.segment}/>}
    {workspace&&section==="ai-settings"&&<AISettings key={workspace.id} workspace={workspace}/>}
    {workspace&&section==="experiments"&&<Experiments key={workspace.id} workspace={workspace}/>}
    {workspace&&!data&&busy&&section==="overview"&&<div className="loading-card" aria-busy="true">Calculating campaign metrics…</div>}
    {workspace&&selected&&section==="overview"&&(selected.rows?<Overview data={selected} workspace={workspace}/>:<section className="panel"><Empty title="Start with an advertising report" details="Import a CSV or XLSX file to calculate metrics and generate your first audit." action={<Link className="button primary" href="/data"><Plus size={16}/> Upload your first report</Link>}/></section>)}
    {selected&&section==="campaigns"&&(campaign?<CampaignDetail campaign={campaign} data={selected}/>:<CampaignTable campaigns={selected.campaigns} currency={selected.currency}/>)}
    {workspace&&selected&&section==="recommendations"&&<RecommendationReview key={workspace.id} items={selected.recommendations} workspace={workspace} data={selected} days={days} changed={()=>refresh(x=>x+1)}/>}
    {workspace&&section==="recommendation-history"&&<RecommendationHistory key={workspace.id} workspace={workspace}/>}
    {workspace&&selected&&section==="budget"&&<Budget key={workspace.id+":"+selected.segment} workspace={workspace} data={selected}/>}
    {workspace&&selected&&section==="creatives"&&<div className="stack"><CreativeLibrary key={workspace.id} workspace={workspace}/><CreativeRecords data={selected}/></div>}
    {workspace&&selected&&section==="evaluation"&&<EvaluationReport workspace={workspace} analysis={selected}/>}
    {selected&&section==="reports"&&<section className="panel"><div className="panel-heading"><div><h2>Campaign audit</h2><p>{shortDate(selected.start)} – {shortDate(selected.end)} · {selected.campaigns.length} campaigns</p></div><div className="button-row"><button className="button" onClick={()=>window.print()}>Print report</button><a className="button primary" href={reportHref}><ArrowDownToLine size={16}/> Download CSV</a></div></div><div className="padded"><CampaignTable campaigns={selected.campaigns} currency={selected.currency}/></div></section>}
   </main>
  </div>
 </div>;
}

function Overview({data,workspace}:{data:Analysis;workspace:Workspace}) {
 const segment=data.segments.find(item=>item.id===data.segment);
 return <div className="stack overview">
  <div className="metric-grid">{definitions.map(({key,title,icon,tone})=><MetricCard key={key} name={title} icon={icon} tone={tone} item={data.metrics[key]} currency={data.currency} delta={data.changes.week?.[key]?.change_pct}/>)}</div>
  <ManagementBrief data={data}/>
  <div className="overview-grid"><TrendChart data={data}/><RecommendationsPreview items={data.recommendations}/></div>
  <div className="quality-strip"><div className="quality-icon"><ShieldCheck size={19}/></div><div><b>Evidence quality</b><span>{data.rows.toLocaleString("en-IN")} compatible rows · {data.delayed_rows?data.delayed_rows+" records after the evidence cutoff":data.pending_rows?data.pending_rows+" unsettled rows":"Cutoff-visible reports"}</span></div><span className="segment-label">{segment?.attribution||"Attribution unspecified"}</span><Link href="/data">Review sources <ArrowRight size={14}/></Link></div>
  <CampaignTable campaigns={data.campaigns} currency={data.currency} compact/>
  {workspace.goals.remaining_budget&&<div className="report-footer"><span>Remaining workspace budget <strong>{fmt(workspace.goals.remaining_budget,workspace.profile.currency)}</strong></span><Link href="/budget">Build a scenario <ArrowRight size={14}/></Link></div>}
 </div>;
}

function CampaignDetail({campaign,data}:{campaign:Analysis["campaigns"][number];data:Analysis}) {
 return <div className="stack"><Link href="/campaigns" className="button small self-start"><ArrowLeft size={15}/> All campaigns</Link>
  <div className="metric-grid">{definitions.map(({key,title,icon,tone})=><MetricCard key={key} name={title} icon={icon} tone={tone} item={campaign.metrics[key]} currency={campaign.currency}/>)}</div>
  <section className="panel"><div className="panel-heading"><div><h2>How these metrics were calculated</h2><p>Definitions, periods and recorded inputs</p></div></div><div className="padded stack compact-stack">
  {["spend","outcomes","cpa","roas","cac","aov","contribution"].map(key=>{const result=campaign.metrics[key];return <details key={key}><summary>{label(key)} · {metric(result.value,result.unit,data.currency)}</summary><p>{result.formula}</p><p>{Object.entries(result.inputs).map(([input,value])=>label(input)+" "+(value??"unknown")).join(" · ")}</p><p>{result.period.filter(Boolean).join(" to ")} · {label(result.status)}</p>{result.caveats.map(caveat=><p key={caveat}>{caveat}</p>)}</details>;})}
  </div></section>
  <section className="panel"><div className="panel-heading"><div><h2>Ad sets and ads</h2><p>{campaign.row_count} source records in the reporting period</p></div></div>
  {campaign.entities.length?<div className="table-scroll"><table><thead><tr><th>Ad or ad set</th><th>Ad set</th><th>Spend</th><th>Outcomes</th><th>ROAS</th></tr></thead><tbody>{campaign.entities.map(item=><tr key={item.id+item.ad_set}><td><b>{item.name}</b></td><td>{item.ad_set||"—"}</td>{["spend","outcomes","roas"].map(key=><td key={key}>{metric(item.metrics[key]?.value,item.metrics[key]?.unit??"",data.currency)}</td>)}</tr>)}</tbody></table></div>:<Empty title="No ad-level data" details="Import an ad or ad-set report to drill down beyond this campaign."/>}</section>
 </div>;
}

function CreativeRecords({data}:{data:Analysis}) {
 return <section className="panel"><div className="panel-heading"><div><h2>Creative delivery records</h2><p>Approval and observed performance come from the imported report.</p></div></div>{data.campaigns.length?<div className="table-scroll"><table><thead><tr><th>Campaign</th><th>Ad-level entities</th><th>Recorded clearance</th><th>Observed outcomes</th></tr></thead><tbody>
 {data.campaigns.map(c=><tr key={c.key}><td><Link className="entity-link" href={"/campaigns/"+c.key}>{c.name}</Link></td><td>{c.entities.length}</td><td><span className={"pill "+(c.clearance==="approved"?"green":"gray")}>{c.clearance==="approved"?"Recorded approved":"Unverified"}</span></td><td>{fmt(c.metrics.outcomes?.value)}</td></tr>)}
 </tbody></table></div>:<Empty title="No creative reports" details="Include ad IDs and creative information in your next performance export."/>}</section>;
}
