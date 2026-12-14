export type Metric = {value:number|null; formula:string; inputs:Record<string,string|null>; status:string; period:[string|null,string|null]; source_ids:string[]; unit:string; caveats:string[]};
export type Metrics = Record<string,Metric>;
export type Profile = {name:string; industry:string; website:string; business_model:string; country:string; currency:string; reporting_timezone:string; platforms:string[]; objective:string};
export type Goals = {target_cpa?:string|null; target_roas?:string|null; maximum_cac?:string|null; average_order_value?:string|null; gross_margin?:string|null; customer_lifetime_value?:string|null; maximum_return_rate?:string|null; monthly_budget?:string|null; remaining_budget?:string|null; minimum_conversions:number; maximum_increase_pct:number; requires_creative_approval:boolean; campaign_caps?:Record<string,string>; channel_caps?:Record<string,string>; blocked_campaigns?:string[]; restrictions?:string};
export type Workspace = {id:string; profile:Profile; goals:Goals; dataset_version:number; demo:boolean};
export type Campaign = {key:string; name:string; platform:string; campaign_id:string; currency:string; metrics:Metrics; row_count:number; clearance:string; evidence_ids:string[]; entities:{name:string; id:string; ad_set:string; metrics:Metrics}[]};
export type Recommendation = {id:string; kind:"reduce"|"scale"|"review"|"pause"; campaign:string; platform:string; campaign_key:string; reasons:string[]; assumptions:string[]; metrics:Metrics; review_required:boolean; decision:string|null; evidence_ids:string[]; action?:string; success_criteria?:string; financial_exposure?:number|null; exposure_basis?:string; observed_spend?:number|null; currency?:string; period?:[string|null,string|null]; confidence?:string; confidence_basis?:string[]; risks?:string[]; decision_changes?:string[]};
export type Point = {date:string; spend:number|null; revenue:number|null; outcomes:number|null; cpa:number|null; roas:number|null};
export type Segment = {id:string; currency:string; platform:string; level:string; attribution:string; event:string; dimensions:string; rows:number};
export type Verdict = {executed:boolean; status:string; detail:string};
export type Analysis = {dataset_version:number;segment:string|null; segments:Segment[]; as_of:string; start:string; end:string; currency:string; rows:number; pending_rows:number; delayed_rows:number; metrics:Metrics; campaigns:Campaign[]; trend:Point[]; changes:Record<string,Record<string,{current:number|null;previous:number|null;change_pct:number|null}>>; recommendations:Recommendation[]; evaluation:Record<string,Verdict>};
export type ImportJob = {id:string; filename:string; status:string; created_at:string; dataset_version:number|null; row_count:number; inserted?:number; duplicates?:number; mapping?:Record<string,string>};
export type Preview = ImportJob & {headers:string[]; preview:Record<string,string>[]; suggested_mapping:Record<string,{column:string;confidence:string}>; fields:string[]; required_fields:string[]};
export type PortfolioRules={minimum_spend:Record<string,string>;shared_caps:{name:string;campaigns:string[];limit:string}[];packages:{key:string;legs:Record<string,string>;exclusive_group:string|null}[];minimum_roas:string|null;maximum_cpa:string|null};
export type PlanInputs = {portfolio?:PortfolioRules|null;budget:string; segment:string|null; max_increase_pct:number|null; target_cpa:string|null; target_roas:string|null; minimum_orders:number; contribution_margin:string|null; experiment_reserve:string; preset:"conservative"|"balanced"|"growth"|"custom"};
export type Plan = {solver?:string;selected_packages?:string[];sensitivity?:{expected_outcomes_low:number;expected_outcomes_high:number;assumption:string};budget:string; funded:string; unallocated:string; status:string; currency:string; diagnostics:string[]; expected_orders:number; expected_revenue:number|null; contribution:number|null; assumptions:string[]; allocations:{key:string;name:string;platform:string;amount:string;expected_orders:number;expected_cpa:number|null;expected_revenue:number|null;expected_contribution:number|null;historical_spend:number;cap:string;binding:string[];evidence_ids:string[]}[];excluded:{key:string;name:string;reasons:string[]}[]; evaluation:Record<string,Verdict>};
export type Scenario = {id:string;name:string;dataset_version:number;inputs:PlanInputs;result:Plan};

export class ApiError extends Error {
  detail: unknown;
  constructor(detail:unknown) {
    super(typeof detail==="string" ? detail : Array.isArray(detail) ? detail.map(x=>x.msg).join(". ") : (detail as {message?:string})?.message ?? "The request could not be completed.");
    this.detail=detail;
  }
}
export async function api<T>(path:string, init?:RequestInit):Promise<T> {
  const response = await fetch("/api"+path,{...init,headers:{...(!(init?.body instanceof FormData)&&init?.body?{"Content-Type":"application/json"}:{}),...init?.headers},cache:"no-store"});
  if (!response.ok) {
    const data=await response.json().catch(()=>null);
    throw new ApiError(data?.detail ?? "The workspace service is unavailable. Check that the local API is running.");
  }
  return response.json() as Promise<T>;
}
export function fmt(value:number|string|null|undefined, currency?:string, compact=false) {
  if (value===null || value===undefined || !Number.isFinite(Number(value))) return "—";
  return new Intl.NumberFormat("en-IN",{
    ...(currency?{style:"currency",currency}:{}),minimumFractionDigits:0,maximumFractionDigits:compact?1:currency?2:1,
    ...(compact?{notation:"compact"}:{})
  }).format(Number(value));
}
export function metric(value:number|null|undefined, unit:string, currency:string) {
  if (value===null || value===undefined) return "—";
  if (unit==="currency") return fmt(value,currency);
  if (unit==="multiple") return value.toFixed(2)+"×";
  if (unit==="rate") return (100*value).toFixed(1)+"%";
  return fmt(value);
}
const acronyms=new Set(["cpa","cac","cpc","roas","ctr","cvr","cpm","aov","mer","api"]);
export const label=(name:string)=>name.replaceAll("_"," ").replace(/\b\w+\b/g,
 word=>acronyms.has(word.toLowerCase())?word.toUpperCase():word[0].toUpperCase()+word.slice(1));
export const platformName = (name:string) => ({meta:"Meta",google:"Google",other:"Other"}[name] ?? label(name));
export function shortDate(value:string) {
  return new Intl.DateTimeFormat("en-IN",{day:"numeric",month:"short",timeZone:"UTC"}).format(new Date(value+"T00:00:00Z"));
}
export const workUrl=(id:string)=>"/workspaces/"+id;
export function query(segment:string|null,days:number) {return "?days="+days+(segment?"&segment="+encodeURIComponent(segment):"");}
