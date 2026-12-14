"use client";
import {Check, Download, FileSpreadsheet, UploadCloud} from "lucide-react";
import {useEffect, useRef, useState} from "react";
import {ApiError, api, ImportJob, label, Preview, Workspace, workUrl} from "./data";
import {Empty, ErrorBanner} from "./ui";

export function Imports({workspace,changed}:{workspace:Workspace;changed:()=>void}) {
  const base=workUrl(workspace.id);
  const [jobs,setJobs]=useState<ImportJob[]>([]);
  const [preview,setPreview]=useState<Preview|null>(null);
  const [mapping,setMapping]=useState<Record<string,string>>({});
  const [busy,setBusy]=useState(false);
  const [error,setError]=useState("");
  const [errors,setErrors]=useState<{row:number;message:string}[]>([]);
  const [notice,setNotice]=useState("");
  const [all,setAll]=useState(false);
  const [dragging,setDragging]=useState(false);
  const [platform,setPlatform]=useState("other");
  const [dateFormat,setDateFormat]=useState("iso");
  const [settled,setSettled]=useState(false);
  const [event,setEvent]=useState("");
  const [attribution,setAttribution]=useState("");
  const fileRef=useRef<HTMLInputElement>(null);

  async function refresh(){setJobs(await api<ImportJob[]>(base+"/imports"));}
  useEffect(()=>{api<ImportJob[]>(base+"/imports").then(setJobs).catch(e=>setError(e.message));},[base]);

  async function upload(file?:File) {
    if(!file) return;
    setBusy(true);setError("");setErrors([]);setNotice("");
    const data=new FormData();data.set("file",file);
    try {
      const result=await api<Preview>(base+"/imports/preview",{method:"POST",body:data});
      if(result.status==="confirmed"){setNotice("This file has already been imported.");setPreview(null);return;}
      setPreview(result);
      setMapping(Object.fromEntries(Object.entries(result.suggested_mapping).map(([field,value])=>[field,value.column])));
      setEvent("");setAttribution("");setSettled(false);
    } catch(e) {setError((e as Error).message);}
    finally {setBusy(false);if(fileRef.current)fileRef.current.value="";}
  }

  async function confirm() {
    if(!preview)return;
    setBusy(true);setError("");setErrors([]);
    try {
      const result=await api<ImportJob>(base+"/imports/"+preview.id+"/confirm",{method:"POST",body:JSON.stringify({
        mapping,platform,date_format:dateFormat,reporting_status:settled?"settled":"unverified",
        conversion_event:event,attribution_window:attribution
      })});
      setNotice(`Imported ${result.inserted??0} ${result.inserted===1?"row":"rows"}. ${result.duplicates??0} overlapping duplicates skipped.`);
      setPreview(null);await refresh();changed();
    } catch(e) {
      setError((e as Error).message);
      if(e instanceof ApiError&&e.detail&&typeof e.detail==="object"){
        const detail=e.detail as {errors?:{row:number;message:string}[]};
        setErrors(detail.errors??[]);
      }
    } finally {setBusy(false);}
  }

  async function rollback(job:ImportJob) {
    if(!window.confirm("Roll back "+job.filename+"? Any scenarios already saved will keep their previous data version."))return;
    try {await api(base+"/imports/"+job.id+"/rollback",{method:"POST"});await refresh();changed();setNotice("Import rolled back.");}
    catch(e){setError((e as Error).message);}
  }

  const visibleFields=preview?.fields.filter(field=>all||preview.required_fields.includes(field)||mapping[field])??[];
  return <div className="stack">
    {error&&<ErrorBanner message={error}/>}
    {errors.length>0&&<ul className="form-errors">{errors.map(item=><li key={item.row}>Row {item.row} · {item.message}</li>)}</ul>}
    {notice&&<div className="inline-alert success" role="status"><Check size={17}/>{notice}</div>}
    <section className="panel">
      <div className="panel-heading"><div><h2>Import performance data</h2><p>Bring a Meta, Google, or generic campaign export.</p></div><a className="button small" href="/api/template.csv"><Download size={15}/> CSV template</a></div>
      <div className={"drop-zone "+(dragging?"dragging":"")} onDragOver={e=>{e.preventDefault();setDragging(true);}} onDragLeave={()=>setDragging(false)} onDrop={e=>{e.preventDefault();setDragging(false);void upload(e.dataTransfer.files[0]);}}>
        <div className="empty-icon"><UploadCloud size={24}/></div><strong>Drop your report here</strong><span>CSV or XLSX · Up to 5 MB</span>
        <input className="sr-only" ref={fileRef} type="file" accept=".csv,.xlsx" aria-label="Advertising report file" onChange={e=>void upload(e.target.files?.[0])}/>
        <button className="button primary" type="button" onClick={()=>fileRef.current?.click()} disabled={busy}>{busy?"Working…":"Choose file"}</button>
      </div>
    </section>
    {preview&&<section className="panel">
      <div className="panel-heading"><div><h2>Review column mapping</h2><p>{preview.filename} · {preview.row_count} rows</p></div><button className="button small" onClick={()=>setAll(!all)}>{all?"Show mapped only":"Show all fields"}</button></div>
      <div className="padded">
        <div className="table-scroll preview-table"><table><thead><tr>{preview.headers.map(name=><th key={name}>{name}</th>)}</tr></thead><tbody>{preview.preview.map((row,index)=><tr key={index}>{preview.headers.map(name=><td key={name}>{row[name]||"—"}</td>)}</tr>)}</tbody></table></div>
        <div className="mapping-grid">{visibleFields.map(field=><label className="field" key={field}><span>{label(field)}{preview.required_fields.includes(field)?" *":""}</span><select aria-label={label(field)+" mapping"} value={mapping[field]??""} onChange={e=>setMapping({...mapping,[field]:e.target.value})}><option value="">Skip column</option>{preview.headers.map(name=><option key={name}>{name}</option>)}</select>{preview.suggested_mapping[field]?.column===mapping[field]&&<small>{preview.suggested_mapping[field]?.confidence==="review"?"Review suggested match":"Auto-mapped"}</small>}</label>)}</div>
        <h3>Defaults for missing columns</h3>
        <div className="field-grid"><label className="field">Platform<select value={platform} onChange={e=>setPlatform(e.target.value)}><option value="other">Other or specified in file</option><option value="meta">Meta</option><option value="google">Google</option></select></label>
        <label className="field">Date format<select value={dateFormat} onChange={e=>setDateFormat(e.target.value)}><option value="iso">YYYY-MM-DD</option><option value="dmy">Day / month / year</option><option value="mdy">Month / day / year</option></select></label>
        <label className="field">Conversion event<input value={event} onChange={e=>setEvent(e.target.value)} placeholder="e.g. purchase"/></label>
        <label className="field">Attribution window<input value={attribution} onChange={e=>setAttribution(e.target.value)} placeholder="e.g. 7-day click"/></label></div>
        <label className="check"><input type="checkbox" checked={settled} onChange={e=>setSettled(e.target.checked)}/> I confirm this export is settled when no report status is provided.</label>
        <p className="muted text-sm">Unverified outcomes stay unknown. Rows without a publication date become visible on import day. Blank currencies use the column currency or your workspace currency.</p>
        <div className="button-row"><button className="button primary" onClick={()=>void confirm()} disabled={busy}>{busy?"Validating…":"Confirm import"}</button><button className="button" onClick={()=>setPreview(null)}>Cancel</button></div>
      </div>
    </section>}
    <section className="panel"><div className="panel-heading"><div><h2>Import history</h2><p>Original files and confirmed dataset versions</p></div><a className="button small" href="/api/demo.csv"><Download size={14}/> Demo CSV</a></div>
      {jobs.length?<div className="table-scroll"><table><thead><tr><th>Source file</th><th>Status</th><th>Rows</th><th>Version</th><th>Actions</th></tr></thead><tbody>
        {jobs.map(job=><tr key={job.id}><td><span className="file-name"><FileSpreadsheet size={15}/>{job.filename}</span></td><td><span className={"pill "+(job.status==="confirmed"?"green":"gray")}>{label(job.status)}</span></td><td>{job.inserted??job.row_count}</td><td>{job.dataset_version??"—"}</td><td><div className="button-row"><a className="button small" href={"/api"+base+"/imports/"+job.id+"/original"}>Original</a>{job.status==="confirmed"&&<button className="button small" onClick={()=>void rollback(job)}>Roll back</button>}</div></td></tr>)}
      </tbody></table></div>:<Empty title="No imports yet" details="Uploaded reports will appear here with their validation and version history."/>}
    </section>
  </div>;
}
