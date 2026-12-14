"use client";
import { Activity, AlertCircle, ArrowDownRight, ArrowRight, ArrowUpRight, Circle, Database, ExternalLink, ListChecks, Search, ShieldCheck, type LucideIcon } from "lucide-react";
import Image from "next/image";
import Link from "next/link";
import {Area, AreaChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis} from "recharts";
import {Analysis, Campaign, Metric, Recommendation, fmt, metric, platformName, shortDate} from "./data";
import {useMemo,useState} from "react";

export function BrandMark() {
  return <Image className="logo-mark" src="/adwise-mark.png" alt="" width={36} height={36} unoptimized />;
}

export function Logo() {
  return <span className="logo"><BrandMark/><span>adwise<span className="logo-tail">.ai</span></span></span>;
}

export function ErrorBanner({message}:{message:string}) {return <div role="alert" className="inline-alert"><AlertCircle size={16}/><span>{message}</span></div>;}

export function Empty({title,details,action}:{title:string;details:string;action?:React.ReactNode}) {
  return <div className="empty"><div className="empty-icon"><Database size={22}/></div><h3>{title}</h3><p>{details}</p>{action}</div>;
}

export function MetricCard({name,item,currency,delta,description,icon:Icon=Activity,tone="violet"}:{name:string;item?:Metric;currency:string;delta?:number|null;description?:string;icon?:LucideIcon;tone?:string}) {
  return <div className="metric-card" data-tone={tone}>
    <div className="metric-header"><span className="metric-icon" aria-hidden="true"><Icon size={16} strokeWidth={1.9}/></span><span className="metric-label">{name}</span></div>
    <strong>{metric(item?.value,item?.unit??"",currency)}</strong>
    <div className="metric-foot">{delta!==undefined&&delta!==null?<><span className={"delta "+(name==="Total spend"?"neutral":(name==="Cost per outcome"?delta<=0:delta>=0)?"positive":"negative")}>{delta>=0?<ArrowUpRight size={13}/>:<ArrowDownRight size={13}/>} {Math.abs(delta).toFixed(1)}%</span><span>vs prior week</span></>:<span>{description??(item?.value===null?"Insufficient evidence":"Selected reporting segment")}</span>}</div>
  </div>;
}

export function TrendChart({data}:{data:Analysis}) {
  const [metricKey,setMetricKey]=useState<"spend"|"outcomes"|"revenue">("spend");
  const color={spend:"#5b4cf0",revenue:"#0f8c83",outcomes:"#3c6ce6"}[metricKey];
  return <section className="panel chart-panel">
    <div className="panel-heading"><div className="panel-heading-copy"><span className="section-icon" aria-hidden="true"><Activity size={17}/></span><div><h2>Performance trend</h2><p>Daily totals from the selected reporting segment</p></div></div><div className="segmented" aria-label="Chart metric">{(["spend","revenue","outcomes"] as const).map(key=><button key={key} className={key===metricKey?"chosen":""} aria-pressed={key===metricKey} onClick={()=>setMetricKey(key)}>{key==="outcomes"?"Outcomes":key==="revenue"?"Revenue":"Spend"}</button>)}</div></div>
    <div className="chart" aria-label={"Daily "+metricKey+" chart"}>
      {data.trend.length?<ResponsiveContainer width="100%" height="100%" minWidth={0}><AreaChart data={data.trend} margin={{top:12,right:15,left:0,bottom:0}}>
       <defs><linearGradient id="trend-fill" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stopColor={color} stopOpacity={0.19}/><stop offset="100%" stopColor={color} stopOpacity={0.02}/></linearGradient></defs>
       <CartesianGrid stroke="#e9eaf4" vertical={false} strokeDasharray="4 4"/>
       <XAxis dataKey="date" tickFormatter={shortDate} tick={{fontSize:11,fill:"#606b84"}} tickLine={false} axisLine={false} minTickGap={22} tickMargin={10}/>
       <YAxis tickFormatter={(value)=>fmt(value,metricKey==="outcomes"?undefined:data.currency,true)} tick={{fontSize:11,fill:"#606b84"}} width={62} tickLine={false} axisLine={false}/>
       <Tooltip labelFormatter={value=>shortDate(String(value))} formatter={value=>fmt(Number(value),metricKey==="outcomes"?undefined:data.currency)} contentStyle={{borderRadius:8,borderColor:"#dddff0",fontSize:12}}/>
       <Area type="monotone" dataKey={metricKey} stroke={color} strokeWidth={2.2} fill="url(#trend-fill)" isAnimationActive={false} activeDot={{r:4}}/>
      </AreaChart></ResponsiveContainer>:<Empty title="No trend to show" details="Import a performance export to see reporting activity here."/>}
    </div>
    <div className="chart-note"><span className="dot" style={{backgroundColor:color}}/> {platformName(data.segments.find(item=>item.id===data.segment)?.platform??"other")} reporting <span className="muted">· {data.as_of&&"Evidence cutoff "+shortDate(data.as_of)}</span></div>
  </section>;
}

export const actionNames={reduce:"Review spend",scale:"Consider scaling",review:"Needs evidence",pause:"Consider pausing"};
const actionClass={reduce:"amber",scale:"green",review:"gray",pause:"amber"};
export function ActionPill({kind}:{kind:Recommendation["kind"]}) {return <span className={"pill "+actionClass[kind]}><span className="pill-dot"/>{actionNames[kind]}</span>;}

export function RecommendationsPreview({items}:{items:Recommendation[]}) {
 return <section className="panel priority"><div className="panel-heading"><div className="panel-heading-copy"><span className="section-icon" aria-hidden="true"><ListChecks size={17}/></span><div><h2>Priority actions</h2><p>{items.length} evidence-linked recommendations</p></div></div><Link className="icon-button" href="/recommendations" aria-label="Open recommendations"><ArrowUpRight size={16}/></Link></div>
 {items.length?<div className="priority-items">{items.slice(0,3).map(item=><Link href={"/recommendations#campaign-"+item.campaign_key} className="priority-item" key={item.id}>
 <div className={"action-icon "+actionClass[item.kind]}>{item.kind==="reduce"?<ArrowDownRight size={17}/>:item.kind==="scale"?<ArrowUpRight size={17}/>:<Circle size={15}/>}</div><div><b>{item.campaign}</b><span>{actionNames[item.kind]} · {platformName(item.platform)}</span></div><ArrowRight size={15}/></Link>)}</div>:<div className="padded muted">Recommendations appear after an eligible data import.</div>}
 <div className="priority-footer"><ShieldCheck size={15}/> Decisions stay in this workspace.</div></section>;
}

export function CampaignTable({campaigns,currency,compact=false}:{campaigns:Campaign[];currency:string;compact?:boolean}) {
  const [search,setSearch]=useState("");
  const [sort,setSort]=useState<"spend"|"name"|"cpa"|"roas">("spend");
  const rows=useMemo(()=>campaigns.filter(item=>item.name.toLowerCase().includes(search.trim().toLowerCase())).sort((a,b)=>sort==="name"?a.name.localeCompare(b.name):(b.metrics[sort]?.value??-1)-(a.metrics[sort]?.value??-1)),[campaigns,search,sort]);
  return <section className="panel">
    <div className="panel-heading"><div><h2>Campaign performance</h2><p>{rows.length} {rows.length===1?"campaign":"campaigns"} in this segment</p></div>
    {compact?<Link className="button small" href="/campaigns">View campaigns <ArrowRight size={14}/></Link>:<div className="table-controls"><label className="search"><Search size={16}/><input type="search" aria-label="Search campaigns" value={search} placeholder="Search campaigns" onChange={ev=>setSearch(ev.target.value)}/></label><select aria-label="Sort campaigns" value={sort} onChange={ev=>setSort(ev.target.value as typeof sort)}><option value="spend">Sort by spend</option><option value="name">Sort by name</option><option value="cpa">Sort by CPA</option><option value="roas">Sort by ROAS</option></select></div>}</div>
    {rows.length?<div className="table-scroll"><table><thead><tr><th>Campaign</th><th>Platform</th><th>Spend</th><th>Revenue</th><th>Outcomes</th><th>CPA</th><th>ROAS</th><th><span className="sr-only">Open</span></th></tr></thead><tbody>
    {(compact?rows.slice(0,5):rows).map(item=><tr key={item.key}><td><Link className="entity-link" href={"/campaigns/"+item.key}>{item.name}</Link></td><td><span className="platform"><span className={"platform-dot "+item.platform}/>{platformName(item.platform)}</span></td>
    {["spend","revenue","outcomes","cpa","roas"].map(key=><td key={key}>{metric(item.metrics[key]?.value,item.metrics[key]?.unit??"",currency)}</td>)}<td><Link href={"/campaigns/"+item.key} className="icon-button" aria-label={"Open "+item.name}><ExternalLink size={14}/></Link></td></tr>)}
    </tbody></table></div>:<Empty title={search?"No matching campaigns":"No campaign records"} details={search?"Try a different campaign name.":"Upload a compatible report to start analysing performance."}/>}
  </section>;
}
