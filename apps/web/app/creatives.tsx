"use client";
import {FileImage, ScanLine, Upload} from "lucide-react";
import {useEffect,useRef,useState} from "react";
import {api,label,Workspace,workUrl} from "./data";
import {Empty,ErrorBanner} from "./ui";

type Observation={kind:string;value:string;location:{box?:number[];timestamp_ms?:number;start_ms?:number;end_ms?:number;start_char?:number;end_char?:number}};
type Asset={id:string;name:string;kind:"image"|"video"|"copy";approval:string;observations:Observation[];copy?:string;semantic_status:string};
function where(value:Observation["location"]){
 if(value.timestamp_ms!==undefined)return (value.timestamp_ms/1000).toFixed(2)+" s";
 if(value.start_ms!==undefined)return (value.start_ms/1000).toFixed(2)+"–"+((value.end_ms??0)/1000).toFixed(2)+" s";
 if(value.start_char!==undefined)return "Characters "+value.start_char+"–"+value.end_char;
 return "Image bounds ("+value.box?.join(", ")+")";
}
export function CreativeLibrary({workspace}:{workspace:Workspace}) {
 const base=workUrl(workspace.id)+"/creatives";
 const [items,setItems]=useState<Asset[]>([]);
 const [selected,setSelected]=useState<Asset|null>(null);
 const [busy,setBusy]=useState(false);
 const [error,setError]=useState("");
 const [name,setName]=useState("");
 const [copy,setCopy]=useState("");
 const [start,setStart]=useState(0);
 const [end,setEnd]=useState(3);
 const input=useRef<HTMLInputElement>(null);
 useEffect(()=>{api<Asset[]>(base).then(setItems).catch(e=>setError(e.message));},[base]);
 function received(value:Asset){setItems(old=>[value,...old.filter(item=>item.id!==value.id)]);setSelected(value);}
 async function inspect(file?:File){
  if(!file)return;
  setBusy(true);setError("");
  try {const body=new FormData();body.set("file",file);received(await api<Asset>(base+"?start_ms="+Math.round(start*1000)+"&end_ms="+Math.round(end*1000),{method:"POST",body}));}
  catch(e){setError((e as Error).message);}finally{setBusy(false);if(input.current)input.current.value="";}
 }
 async function inspectCopy(event:React.FormEvent){
  event.preventDefault();setBusy(true);setError("");
  try{received(await api<Asset>(base+"/copy",{method:"POST",body:JSON.stringify({name,text:copy})}));setName("");setCopy("");}
  catch(e){setError((e as Error).message);}finally{setBusy(false);}
 }
 const url=(item:Asset)=>"/api"+base+"/"+item.id+"/content";
 return <div className="stack">
 {error&&<ErrorBanner message={error}/>}
 <section className="panel"><div className="panel-heading"><div><h2>Creative inspection</h2><p>Upload images or an MP4, or inspect exact excerpts from ad copy.</p></div></div>
 <div className="padded stack compact-stack"><div className="button-row"><label className="field">Video start (seconds)<input type="number" min={0} max={29} step=".1" value={start} onChange={event=>setStart(Number(event.target.value))}/></label><label className="field">Video end (seconds)<input type="number" min={0.1} max={30} step=".1" value={end} onChange={event=>setEnd(Number(event.target.value))}/></label></div>
 <input ref={input} className="sr-only" aria-label="Creative file" type="file" accept=".jpg,.jpeg,.png,.webp,.mp4" onChange={event=>void inspect(event.target.files?.[0])}/>
 <div className="button-row"><button className="button primary" disabled={busy} onClick={()=>input.current?.click()}><Upload size={16}/> Inspect file</button><p className="muted text-sm">Up to 5 MB. Video intervals up to 8 seconds.</p></div>
 <details><summary>Inspect ad copy instead</summary><form className="stack compact-stack" onSubmit={inspectCopy}><label className="field">Creative name<input value={name} onChange={event=>setName(event.target.value)} required/></label><label className="field">Ad copy<textarea rows={3} value={copy} onChange={event=>setCopy(event.target.value)} required/></label><div className="button-row"><button className="button primary" disabled={busy}><ScanLine size={15}/> Inspect copy</button></div></form></details></div>
 </section>
 {items.length>0?<div className="overview-grid"><section className="panel"><div className="panel-heading"><div><h2>Workspace assets</h2><p>{items.length} inspected versions</p></div></div><div className="padded">
 <div className="asset-grid">{items.map(item=><button key={item.id} className={"asset-tile "+(item.id===selected?.id?"selected":"")} onClick={()=>setSelected(item)}>
   {item.kind==="copy"?<span className="asset-placeholder"><FileImage size={23}/></span>:<img src={url(item)+"?poster=true"} alt="" loading="lazy"/>}<b>{item.name}</b><span>{label(item.kind)} · Clearance unverified</span>
 </button>)}</div></div></section>
 <section className="panel"><div className="panel-heading"><div><h2>{selected?.name??"Evidence locations"}</h2><p>Observations for the selected version</p></div></div>{selected?<div className="padded stack compact-stack">
 {selected.kind==="image"&&<img className="asset-feature" src={url(selected)} alt={selected.name}/>}
 {selected.kind==="video"&&<video className="asset-feature" src={url(selected)} poster={url(selected)+"?poster=true"} controls preload="none"/>}
 {selected.copy&&<blockquote className="callout">{selected.copy}</blockquote>}
 {selected.observations.length?<ul className="plain-list">{selected.observations.map((obs,index)=><li key={index}>{obs.value} <small className="muted">· {where(obs.location)}</small></li>)}</ul>:<p className="muted">No literal price, percentage or CTA was found in this copy.</p>}
 <div className="callout">Semantic interpretation and creative approval require review.</div></div>:<Empty title="Choose a creative" details="Select an asset to view observed details and evidence locations."/>}</section></div>:null}
 </div>;
}
