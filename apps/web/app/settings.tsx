"use client";
import {useState} from "react";
import {Save} from "lucide-react";
import {api,Goals,Profile,Workspace,workUrl} from "./data";
import {ErrorBanner} from "./ui";

const emptyProfile:Profile={name:"",industry:"",website:"",business_model:"",country:"India",currency:"INR",reporting_timezone:"Asia/Kolkata",platforms:[],objective:"conversions"};
const emptyGoals:Goals={minimum_conversions:15,maximum_increase_pct:25,requires_creative_approval:false};

export function Settings({workspace,onSaved,create=false}:{workspace:Workspace;onSaved:(workspace:Workspace)=>void;create?:boolean}) {
 const [profile,setProfile]=useState<Profile>(create?emptyProfile:workspace.profile);
 const [goals,setGoals]=useState<Goals>(create?emptyGoals:workspace.goals);
 const [busy,setBusy]=useState(false);
 const [error,setError]=useState("");
 const [notice,setNotice]=useState("");
 const profileFields:[keyof Pick<Profile,"name"|"industry"|"website"|"business_model"|"country"|"currency"|"reporting_timezone">,string][]=[
  ["name","Business name"],["industry","Industry"],["website","Website"],["business_model","Business model"],
  ["country","Country"],["currency","Currency code"],["reporting_timezone","Reporting timezone"]];
 const goalFields:[keyof Pick<Goals,"target_cpa"|"target_roas"|"maximum_cac"|"average_order_value"|"gross_margin"|"customer_lifetime_value"|"maximum_return_rate"|"monthly_budget"|"remaining_budget">,string][]=[
  ["target_cpa","Target CPA"],["target_roas","Minimum ROAS"],["maximum_cac","Maximum CAC"],
  ["average_order_value","Average order value"],["gross_margin","Pre-ad contribution margin (0–1)"],
  ["customer_lifetime_value","Customer lifetime value"],["maximum_return_rate","Maximum return rate (0–1)"],
  ["monthly_budget","Monthly budget"],["remaining_budget","Remaining budget"]];
 async function submit(e:React.FormEvent) {
  e.preventDefault();setBusy(true);setError("");setNotice("");
  try{
   const result=await api<Workspace>(create?"/workspaces":workUrl(workspace.id)+"/settings",
       {method:create?"POST":"PUT",body:JSON.stringify({profile,goals})});
   onSaved(result);setNotice("Workspace settings saved.");
  }catch(e){setError((e as Error).message);}finally{setBusy(false);}
 }
 return <form className="stack" onSubmit={submit}>
  {error&&<ErrorBanner message={error}/>}
  {notice&&<div className="inline-alert success" role="status">{notice}</div>}
  <section className="panel"><div className="panel-heading"><div><h2>Business profile</h2><p>Context for metrics, dates and forecasts.</p></div></div>
   <div className="padded field-grid">{profileFields.map(([field,title])=><label key={field} className="field">{title}<input value={profile[field]} required={["name","currency","reporting_timezone"].includes(field)} disabled={field==="reporting_timezone"&&!create&&workspace.dataset_version>0} onChange={e=>setProfile({...profile,[field]:e.target.value})}/></label>)}
   <label className="field">Business objective<select value={profile.objective} onChange={e=>setProfile({...profile,objective:e.target.value})}><option value="conversions">Qualified conversions</option><option value="revenue">Attributed revenue</option><option value="contribution">Contribution profit</option></select></label>
   <label className="field">Advertising platforms<select value={profile.platforms.join(",")} onChange={e=>setProfile({...profile,platforms:e.target.value?e.target.value.split(","):[]})}><option value="">Choose platforms</option><option value="meta">Meta</option><option value="google">Google</option><option value="meta,google">Meta and Google</option><option value="other">Other</option></select></label></div>
  </section>
  <section className="panel"><div className="panel-heading"><div><h2>Goals and restrictions</h2><p>Unknown inputs stay blank. Mandatory restrictions can hold a recommendation.</p></div></div>
   <div className="padded stack compact-stack"><div className="field-grid">{goalFields.map(([field,title])=><label key={field} className="field">{title}<input type="number" min={0} max={field==="gross_margin"||field==="maximum_return_rate"?1:undefined} step="any" value={goals[field]??""} placeholder="Optional" onChange={e=>setGoals({...goals,[field]:e.target.value||null})}/></label>)}
   <label className="field">Minimum qualifying outcomes<input type="number" min={1} value={goals.minimum_conversions} onChange={e=>setGoals({...goals,minimum_conversions:Number(e.target.value)})}/></label>
   <label className="field">Meta incremental ceiling<input type="number" min={0} step="any" value={goals.channel_caps?.meta??""} onChange={e=>{const caps={...goals.channel_caps};if(e.target.value)caps.meta=e.target.value;else delete caps.meta;setGoals({...goals,channel_caps:caps});}}/></label>
   <label className="field">Google incremental ceiling<input type="number" min={0} step="any" value={goals.channel_caps?.google??""} onChange={e=>{const caps={...goals.channel_caps};if(e.target.value)caps.google=e.target.value;else delete caps.google;setGoals({...goals,channel_caps:caps});}}/></label>
   <label className="field">Maximum incremental spend (%)<input type="number" min={0} max={100} value={goals.maximum_increase_pct} onChange={e=>setGoals({...goals,maximum_increase_pct:Number(e.target.value)})}/></label></div>
   <label className="check"><input type="checkbox" checked={goals.requires_creative_approval} onChange={e=>setGoals({...goals,requires_creative_approval:e.target.checked})}/> Require explicit creative approval before planning spend.</label>
   <label className="field">Additional campaign restrictions<textarea rows={3} maxLength={1000} value={goals.restrictions??""} onChange={e=>setGoals({...goals,restrictions:e.target.value})} placeholder="Unencoded requirements will hold the affected allocation for review."/></label>
   <div className="button-row"><button className="button primary" disabled={busy}><Save size={15}/>{create?"Create workspace":"Save settings"}</button></div></div>
  </section>
 </form>;
}
