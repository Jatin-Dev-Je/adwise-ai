from __future__ import annotations

import csv
import io
import os
import secrets
import subprocess
import time
from datetime import date, datetime, timedelta
from functools import lru_cache
from zoneinfo import ZoneInfo

from fastapi import Depends, FastAPI, File, HTTPException, Request, Response, UploadFile
from fastapi.responses import JSONResponse
from sqlalchemy import delete, func, select, update
from sqlalchemy.exc import IntegrityError

from . import analytics, creatives, demo, ingestion
from .contracts import CreativeCopy, Goals, ImportInput, PlanInput, Profile, Question, ReviewInput, SaveScenario, WorkspaceInput
from .evaluate import evaluate_plan, evaluate_scope
from .planning import plan_budget
from .intelligence import ExperimentInput, design_experiment
from .analyst import run_analyst
from . import ai_ledger, diagnostics
from .providers import AIInput, ProviderError, configured_provider
from .recommendation_details import observed_window
from .store import AgentRun, Base, BrowserSession, CreativeAsset, ImportJob, ManagerReview, Performance, RecommendationEvent, Scenario, Workspace, connect, digest, now

COOKIE = "adwise_session"
SESSION_AGE = 60 * 60 * 24 * 7
MAX_RECORDS = 100_000
MAX_WORKSPACES = 10


def fail(status, message):
    raise HTTPException(status, detail=message)


def import_view(job):
    return dict(id=job.id, filename=job.filename, status=job.status, created_at=job.created_at,
                dataset_version=job.dataset_version, **job.info)


def workspace_view(workspace):
    return dict(id=workspace.id, profile=workspace.profile, goals=workspace.goals,
                dataset_version=workspace.dataset_version, demo=workspace.demo)


def stage_data(db, workspace, raw, filename, headers, rows):
    job = ImportJob(workspace_id=workspace.id, raw=raw, filename=filename, digest=digest(raw),
                    info={"row_count": len(rows), "headers": headers})
    db.add(job)
    db.flush()
    return job


def finish_import(db, workspace, job, rows, info):
    # The write lock is taken before checking overlaps. PostgreSQL locks the workspace row.
    db.execute(update(Workspace).where(Workspace.id == workspace.id)
               .values(dataset_version=Workspace.dataset_version + 1))
    db.refresh(workspace)
    db.refresh(job)
    if job.status != "preview":
        if job.status == "confirmed":
            db.rollback()
            return
        fail(409, "This upload is no longer pending confirmation.")
    existing = {}
    keys = [row["row_key"] for row in rows]
    for i in range(0, len(keys), 400):
        found = db.scalars(select(Performance).where(Performance.workspace_id == workspace.id,
                                                    Performance.row_key.in_(keys[i:i+400])))
        existing.update({row.row_key: row.payload for row in found})
    def meaning(row):
        return {k: v for k, v in row.items() if k != "source_row"}
    conflicts = [row["source_row"] for row in rows if row["row_key"] in existing and
                 meaning(row) != meaning(existing[row["row_key"]])]
    if conflicts:
        fail(409, {"message": "Overlapping records disagree. Roll back the old import or remove overlapping rows.",
                   "rows": conflicts[:20]})
    new_rows = [row for row in rows if row["row_key"] not in existing]
    count = db.scalar(select(func.count()).select_from(Performance).where(Performance.workspace_id == workspace.id))
    if count + len(new_rows) > MAX_RECORDS:
        fail(422, "Workspace record limit reached. Roll back an import before adding more records.")
    db.add_all([Performance(workspace_id=workspace.id, import_id=job.id, row_key=row["row_key"],
                            report_date=row["date"], available_on=row["available_on"], payload=row)
                for row in new_rows])
    job.status = "confirmed"
    job.dataset_version = workspace.dataset_version
    job.info = {**job.info, **info, "inserted": len(new_rows), "duplicates": len(rows) - len(new_rows)}
    db.commit()


@lru_cache(maxsize=2)
def demo_evidence(day,zone):
    raw = demo.demo_csv(day)
    headers, rows = ingestion.read_sheet(raw,"nila-demo.csv")
    normalized, problems, totals = ingestion.normalize(rows,{key:key for key in headers},
        dict(date_format="iso",currency="INR",platform="other",reporting_timezone=zone,
             conversion_event="purchase",attribution_window="7-day click",reporting_status="settled"))
    if problems:
        raise RuntimeError("Synthetic dataset failed its import checks")
    return raw,headers,rows,normalized,totals


def seed_workspace(db, owner):
    profile = Profile.model_validate(demo.DEMO_PROFILE)
    goals = Goals.model_validate(demo.DEMO_GOALS)
    ws = Workspace(owner=owner, demo=True, profile=profile.model_dump(mode="json"), goals=goals.model_dump(mode="json"))
    db.add(ws)
    db.flush()
    raw,headers,rows,normalized,totals=demo_evidence(datetime.now(ZoneInfo(profile.reporting_timezone)).date(),
                                                   profile.reporting_timezone)
    job = stage_data(db, ws, raw, "nila-demo.csv", headers, rows)
    finish_import(db, ws, job, normalized, {"totals_ignored": totals, "synthetic": True})
    image, mime, observed = creatives.image_evidence(demo.creative_image())
    copy = "Everyday essentials in calming colours. Shop now for ₹1,199."
    db.add_all([CreativeAsset(workspace_id=ws.id,name="Everyday essentials poster (synthetic)",kind="image",mime=mime,
                             digest=digest(image),original=image,poster=image,observations=observed),
                CreativeAsset(workspace_id=ws.id,name="Everyday essentials copy (synthetic)",kind="copy",mime="text/plain",
                              digest=digest(copy.encode()),original=copy.encode(),
                              observations={**creatives.copy_evidence(copy),"copy":copy})])
    db.commit()
    return ws


def inspect_data(db, workspace, segment=None, days=30, cutoff=None, *, include_records=False):
    profile = Profile.model_validate(workspace.profile)
    goals = Goals.model_validate(workspace.goals)
    today = datetime.now(ZoneInfo(profile.reporting_timezone)).date()
    cutoff = min(cutoff or today, today)
    eligible = list(db.scalars(select(Performance).where(Performance.workspace_id == workspace.id,
                    Performance.report_date <= cutoff.isoformat(), Performance.available_on <= cutoff.isoformat())
                    .order_by(Performance.report_date, Performance.row_key)))
    payloads = [dict(row.payload, import_id=row.import_id) for row in eligible]
    buckets = analytics.get_groups(payloads)
    options = sorted(buckets, key=lambda key: (key[0] != profile.currency,
                     -sum(analytics.D(row["values"]["spend"]) for row in buckets[key]), key))
    chosen = next((key for key in options if analytics.group_id(key) == segment), options[0] if options and segment is None else None)
    if segment and not chosen:
        fail(404, "That reporting segment is unavailable at this date.")
    selected = buckets[chosen] if chosen else []
    end = date.fromisoformat(max(row["date"] for row in selected)) if selected else cutoff
    start = end - timedelta(days=days - 1)
    rows = [row for row in selected if row["date"] >= start.isoformat()]
    campaign_stats = analytics.summaries(rows, goals.gross_margin)
    computed = analytics.metrics(rows, goals.gross_margin)
    delayed = db.scalar(select(func.count()).select_from(Performance).where(
        Performance.workspace_id == workspace.id, Performance.report_date <= cutoff.isoformat(),
        Performance.available_on > cutoff.isoformat()))
    recs = analytics.recommendations(campaign_stats, goals, workspace.dataset_version,
                                    (analytics.group_id(chosen) if chosen else "") + ":" + str(days),profile.currency)
    reviews = {review.recommendation_id: review.decision for review in db.scalars(
        select(ManagerReview).where(ManagerReview.workspace_id == workspace.id))}
    for rec in recs:
        rec["decision"] = reviews.get(rec["id"])
    info = {"dataset_version":workspace.dataset_version,"segment": analytics.group_id(chosen) if chosen else None,
            "segments": [{"id": analytics.group_id(key), "currency": key[0], "platform": key[1], "level": key[2],
                          "attribution": key[4], "event": key[5], "dimensions": key[7], "rows": len(buckets[key])} for key in options],
            "as_of": cutoff.isoformat(), "start": start.isoformat(), "end": end.isoformat(),
            "currency": chosen[0] if chosen else profile.currency, "rows": len(rows),
            "pending_rows": sum(row["reporting_status"] != "settled" for row in rows),
            "delayed_rows": delayed or 0, "metrics": computed,
            "campaigns": campaign_stats, "trend": analytics.trends(rows, goals.gross_margin),
            "changes": analytics.period_changes(selected, goals.gross_margin), "recommendations": recs,
            "evaluation": evaluate_scope(rows, cutoff.isoformat(), computed)}
    if include_records:
        return profile, goals, info, selected
    return profile, goals, info


def runtime_plan(db, workspace, inputs):
    profile, goals, data = inspect_data(db, workspace, inputs.segment)
    if profile.currency in {"JPY","KRW","VND"} and (inputs.budget % 1 or inputs.experiment_reserve % 1 or
        any(value % 1 for value in (*goals.campaign_caps.values(),*goals.channel_caps.values(),
            goals.remaining_budget or 0))):
        fail(422, f"{profile.currency} budget limits require whole units.")
    if inputs.portfolio:
        known={campaign["key"] for campaign in data["campaigns"]}
        used=set(inputs.portfolio.minimum_spend) | {key for rule in inputs.portfolio.shared_caps for key in rule.campaigns}
        used |= {key for rule in inputs.portfolio.packages for key in rule.legs}
        if used-known:
            fail(422,"Portfolio rules refer to campaigns outside the current compatible segment.")
        if profile.currency in {"JPY","KRW","VND"} and any(value%1 for value in (
            *inputs.portfolio.minimum_spend.values(),*(rule.limit for rule in inputs.portfolio.shared_caps),
            *(value for rule in inputs.portfolio.packages for value in rule.legs.values()))):
            fail(422,"Portfolio limits require whole units in this currency.")
    plan = plan_budget(data["campaigns"], profile, goals, inputs)
    audit = evaluate_plan(plan, data["campaigns"], goals, inputs.budget, inputs)
    if any(item["status"] == "verified_violation" for item in audit.values()):
        fail(409, "The budget plan failed independent checks. Keep funds unallocated and review the inputs.")
    return {**plan, "evaluation": audit, "dataset_version": workspace.dataset_version, "segment": data["segment"],
            "policy_inputs": goals.model_dump(mode="json"), "evidence_cutoff": data["as_of"], "evidence_period": [data["start"],data["end"]]}


def create_app(database_url=None, *, provider_factory=configured_provider):
    engine, sessions = connect(database_url)
    from contextlib import asynccontextmanager

    @asynccontextmanager
    async def lifespan(_):
        if engine.dialect.name == "sqlite":
            Base.metadata.create_all(engine)
        yield

    app = FastAPI(title="Adwise AI", version="0.1.0", lifespan=lifespan)

    @app.middleware("http")
    async def enforce_request_boundaries(request: Request, call_next):
        if request.method in ("POST", "PUT", "DELETE", "PATCH"):
            allowed = {"http://localhost:3000", "http://127.0.0.1:3000",
                       os.getenv("ADWISE_PUBLIC_ORIGIN", "http://localhost:3000")}
            origin = request.headers.get("origin")
            if (origin and origin not in allowed) or request.headers.get("sec-fetch-site") == "cross-site":
                return JSONResponse({"detail": "This operation requires a same-origin request."}, status_code=403)
            size = request.headers.get("content-length", "0")
            if not size.isdigit() or int(size) > ingestion.MAX_BYTES + 100_000:
                return JSONResponse({"detail": "Upload exceeds 5 MB."}, status_code=413)
        response = await call_next(request)
        if request.url.path.startswith("/api/"):
            response.headers["Cache-Control"] = "private, no-store"
            response.headers["X-Content-Type-Options"] = "nosniff"
        return response

    def get_db():
        with sessions() as db:
            yield db

    def current(request: Request, db=Depends(get_db)):
        token = request.cookies.get(COOKIE)
        session = db.get(BrowserSession, digest(token.encode())) if token and len(token) < 130 else None
        if not session or session.expires_at <= time.time():
            fail(401, "Start or reopen a local workspace session.")
        return session.id

    def scoped(wid: str, owner=Depends(current), db=Depends(get_db)):
        workspace = db.scalar(select(Workspace).where(Workspace.id == wid, Workspace.owner == owner))
        if workspace is None:
            fail(404, "Workspace not found.")
        return workspace

    @app.get("/api/health")
    def health():
        return {"status": "ok", "mode": "local"}

    @app.post("/api/session")
    def session(request: Request, response: Response, db=Depends(get_db)):
        token = request.cookies.get(COOKIE)
        entry = db.get(BrowserSession, digest(token.encode())) if token and len(token) < 130 else None
        if not entry or entry.expires_at <= time.time():
            token = secrets.token_urlsafe(32)
            entry = BrowserSession(id=digest(token.encode()), expires_at=int(time.time()) + SESSION_AGE)
            db.add(entry)
            db.flush()
        workspaces = list(db.scalars(select(Workspace).where(Workspace.owner == entry.id).order_by(Workspace.created_at)))
        if not workspaces:
            workspaces = [seed_workspace(db, entry.id)]
        response.set_cookie(COOKIE, token, max_age=SESSION_AGE, httponly=True, samesite="lax",
                            secure=os.getenv("ADWISE_SECURE_COOKIES", "0") == "1", path="/")
        return {"workspaces": [workspace_view(ws) for ws in workspaces]}

    @app.post("/api/workspaces", status_code=201)
    def new_workspace(payload: WorkspaceInput, owner=Depends(current), db=Depends(get_db)):
        count = db.scalar(select(func.count()).select_from(Workspace).where(Workspace.owner == owner))
        if count >= MAX_WORKSPACES:
            fail(422, "This local session has reached its workspace limit.")
        workspace = Workspace(owner=owner, profile=payload.profile.model_dump(mode="json"),
                              goals=payload.goals.model_dump(mode="json"))
        db.add(workspace)
        db.commit()
        return workspace_view(workspace)

    @app.put("/api/workspaces/{wid}/settings")
    def update_workspace(payload: WorkspaceInput, workspace=Depends(scoped), db=Depends(get_db)):
        existing = Profile.model_validate(workspace.profile)
        if workspace.dataset_version and payload.profile.reporting_timezone != existing.reporting_timezone:
            fail(409, "Use a new workspace to change reporting timezone after importing data.")
        workspace.profile = payload.profile.model_dump(mode="json")
        workspace.goals = payload.goals.model_dump(mode="json")
        db.commit()
        return workspace_view(workspace)

    @app.get("/api/workspaces/{wid}/analysis")
    def analysis(workspace=Depends(scoped), db=Depends(get_db), segment: str | None = None,
                 days: int = 30, as_of: date | None = None):
        if not 1 <= days <= 365:
            fail(422, "Choose a period of 1 to 365 days.")
        return inspect_data(db, workspace, segment, days, as_of)[2]

    @app.get("/api/workspaces/{wid}/imports")
    def list_imports(workspace=Depends(scoped), db=Depends(get_db)):
        jobs = db.scalars(select(ImportJob).where(ImportJob.workspace_id == workspace.id)
                          .order_by(ImportJob.created_at.desc()).limit(50))
        return [import_view(job) for job in jobs]

    @app.post("/api/workspaces/{wid}/imports/preview")
    def preview(file: UploadFile = File(...), workspace=Depends(scoped), db=Depends(get_db)):
        filename = str(file.filename or "").replace("\\", "/").split("/")[-1][:140]
        raw = file.file.read(ingestion.MAX_BYTES + 1)
        try:
            headers, rows = ingestion.read_sheet(raw, filename)
        except (ValueError, csv.Error) as exc:
            fail(422, str(exc))
        job = db.scalar(select(ImportJob).where(ImportJob.workspace_id == workspace.id, ImportJob.digest == digest(raw),
                        ImportJob.status.in_(("preview", "confirmed"))).order_by(ImportJob.created_at.desc()))
        if job is None:
            job = stage_data(db, workspace, raw, filename, headers, rows)
            db.commit()
        return {**import_view(job), "headers": headers, "preview": rows[:5], "suggested_mapping": ingestion.mappings(headers),
                "fields": list(ingestion.ALIASES), "required_fields": list(ingestion.REQUIRED)}

    def get_import(db, workspace, import_id):
        job = db.scalar(select(ImportJob).where(ImportJob.workspace_id == workspace.id, ImportJob.id == import_id))
        if job is None:
            fail(404, "Import not found.")
        return job

    @app.post("/api/workspaces/{wid}/imports/{import_id}/confirm")
    def confirm(import_id: str, mapping: ImportInput, workspace=Depends(scoped), db=Depends(get_db)):
        job = get_import(db, workspace, import_id)
        if job.status == "confirmed":
            return import_view(job)
        if job.status != "preview":
            fail(409, "Upload this file again to replace a rolled-back import.")
        headers, rows = ingestion.read_sheet(job.raw, job.filename)
        if set(filter(None, mapping.mapping.values())) - set(headers):
            fail(422, "A mapped column does not exist in the uploaded file.")
        profile = Profile.model_validate(workspace.profile)
        defaults = mapping.model_dump() | {"currency": mapping.currency or profile.currency,
                                          "reporting_timezone": profile.reporting_timezone,
                                          "imported_on": datetime.now(ZoneInfo(profile.reporting_timezone)).date().isoformat()}
        try:
            normalized, errors, totals = ingestion.normalize(rows, mapping.mapping, defaults)
        except ValueError as exc:
            fail(422, str(exc))
        if errors or not normalized:
            fail(422, {"message": "Fix the invalid rows before confirming this import.", "errors": errors[:30],
                       "total_errors": len(errors), "totals_ignored": totals})
        try:
            finish_import(db, workspace, job, normalized, {"totals_ignored": totals,
                          "mapping": mapping.mapping, "defaults": {k:v for k,v in defaults.items() if k!="mapping"}})
        except IntegrityError:
            db.rollback()
            fail(409, "A concurrent import changed the dataset. Refresh and retry.")
        return import_view(job)

    @app.post("/api/workspaces/{wid}/imports/{import_id}/rollback")
    def rollback(import_id: str, workspace=Depends(scoped), db=Depends(get_db)):
        job = get_import(db, workspace, import_id)
        if job.status == "confirmed":
            db.execute(update(Workspace).where(Workspace.id == workspace.id)
                       .values(dataset_version=Workspace.dataset_version + 1))
            db.refresh(job)
            if job.status == "confirmed":
                db.execute(delete(Performance).where(Performance.workspace_id == workspace.id, Performance.import_id == job.id))
                job.status = "rolled_back"
                db.commit()
            else:
                db.rollback()
        return import_view(job)

    @app.get("/api/workspaces/{wid}/imports/{import_id}/original")
    def original(import_id: str, workspace=Depends(scoped), db=Depends(get_db)):
        job = get_import(db, workspace, import_id)
        suffix = ".xlsx" if job.filename.lower().endswith(".xlsx") else ".csv"
        return Response(job.raw, media_type="application/octet-stream",
                        headers={"Content-Disposition": f'attachment; filename="adwise-import-{job.id[:8]}{suffix}"'})

    @app.post("/api/workspaces/{wid}/plan")
    def run_plan(inputs: PlanInput, workspace=Depends(scoped), db=Depends(get_db)):
        return runtime_plan(db, workspace, inputs)

    @app.get("/api/workspaces/{wid}/scenarios")
    def scenarios(workspace=Depends(scoped), db=Depends(get_db)):
        return [dict(id=x.id, name=x.name, dataset_version=x.dataset_version, inputs=x.inputs, result=x.result)
                for x in db.scalars(select(Scenario).where(Scenario.workspace_id == workspace.id)
                                    .order_by(Scenario.created_at.desc()).limit(30))]

    @app.post("/api/workspaces/{wid}/scenarios", status_code=201)
    def save_scenario(payload: SaveScenario, workspace=Depends(scoped), db=Depends(get_db)):
        result = runtime_plan(db, workspace, payload.plan)
        item = Scenario(workspace_id=workspace.id, name=payload.name, dataset_version=workspace.dataset_version,
                        inputs=payload.plan.model_dump(mode="json"), result=result)
        db.add(item)
        db.commit()
        return {"id": item.id, "name": item.name, "result": result}

    @app.put("/api/workspaces/{wid}/recommendations/{recommendation_id}")
    def review(recommendation_id: str, payload: ReviewInput, workspace=Depends(scoped), db=Depends(get_db),
               segment: str | None = None, days: int = 30):
        _,goals,data=inspect_data(db,workspace,segment,days)
        current_rec=next((rec for rec in data["recommendations"] if rec["id"]==recommendation_id),None)
        historical=db.scalar(select(RecommendationEvent).where(RecommendationEvent.workspace_id==workspace.id,
                              RecommendationEvent.recommendation_id==recommendation_id)
                              .order_by(RecommendationEvent.created_at).limit(1))
        if current_rec is None and historical is None:
            fail(404,"This recommendation is unavailable in this workspace.")
        if payload.implemented_on and payload.implemented_on.isoformat()>data["as_of"]:
            fail(422,"Implementation dates cannot be after the workspace reporting date.")
        if payload.decision=="implemented" and historical is None:
            fail(409,"Record a manager review before marking a recommendation as implemented.")
        snapshot=historical.snapshot if historical else {"recommendation":current_rec,"dataset_version":workspace.dataset_version,
                  "segment":data["segment"],"cutoff":data["as_of"],"goals":goals.model_dump(mode="json")}
        event_details=payload.model_dump(mode="json")
        if payload.decision=="implemented" and historical and "expected" in historical.details:
            event_details["expected"]=historical.details["expected"]
        if payload.amount is not None and current_rec and current_rec["kind"]=="scale":
            try:
                profile=Profile.model_validate(workspace.profile)
                candidates=[x for x in data["campaigns"] if x["key"]==current_rec["campaign_key"]]
                scenario=PlanInput(budget=payload.amount,segment=data["segment"],preset="conservative")
                estimate=plan_budget(candidates,profile,goals,scenario)
                audit=evaluate_plan(estimate,candidates,goals,payload.amount,scenario)
                if not any(item["status"]=="verified_violation" for item in audit.values()):
                    event_details["expected"]={"outcomes":estimate["expected_orders"],"amount_funded":estimate["funded"],
                                   "assumptions":estimate["assumptions"]}
            except ValueError:
                event_details["expected"]=None
        item = db.scalar(select(ManagerReview).where(ManagerReview.workspace_id == workspace.id,
                                                   ManagerReview.recommendation_id == recommendation_id))
        if item is None:
            item = ManagerReview(workspace_id=workspace.id, recommendation_id=recommendation_id)
            db.add(item)
        item.decision = payload.decision
        item.changed_at = now()
        db.add(RecommendationEvent(workspace_id=workspace.id,recommendation_id=recommendation_id,
                  decision=payload.decision,snapshot=snapshot,details=event_details))
        db.commit()
        return {"decision":item.decision,"external_action":False}

    @app.get("/api/workspaces/{wid}/recommendation-history")
    def recommendation_history(workspace=Depends(scoped),db=Depends(get_db)):
        events=db.scalars(select(RecommendationEvent).where(RecommendationEvent.workspace_id==workspace.id)
                         .order_by(RecommendationEvent.created_at.desc(),RecommendationEvent.id.desc()).limit(50))
        output=[]
        segments={}
        for entry in events:
            historical=entry.snapshot
            details=entry.details
            followup=None
            segment=historical["segment"]
            if details.get("implemented_on") and segment:
                if segment not in segments:
                    try:
                        segments[segment]=inspect_data(db,workspace,segment,include_records=True)[3]
                    except HTTPException as exc:
                        if exc.status_code!=404:
                            raise
                        segments[segment]=[]
                followup=observed_window(segments[segment],historical["recommendation"]["campaign_key"],details["implemented_on"])
            output.append({"id":entry.id,"created_at":entry.created_at,"decision":entry.decision,
                           "snapshot":historical,"details":details,"followup":followup})
        return output

    def creative_view(item):
        return {"id":item.id,"name":item.name,"kind":item.kind,"created_at":item.created_at,
                "approval":"unverified", **item.observations}

    def stored_asset(db, workspace, raw, key, build):
        cache_key = digest(digest(raw).encode() + b":" + creatives.VERSION.encode() + b":" + key.encode())
        found = db.scalar(select(CreativeAsset).where(CreativeAsset.workspace_id==workspace.id,
                                                      CreativeAsset.digest==cache_key))
        if found:
            return creative_view(found)
        original, mime, kind, filename, poster, observations = build()
        item = CreativeAsset(workspace_id=workspace.id,digest=cache_key,name=filename,kind=kind,mime=mime,
                             original=original,poster=poster,observations=observations)
        db.add(item)
        try:
            db.commit()
        except IntegrityError:
            db.rollback()
            found = db.scalar(select(CreativeAsset).where(CreativeAsset.workspace_id==workspace.id,
                                                          CreativeAsset.digest==cache_key))
            if found:
                return creative_view(found)
            raise
        return creative_view(item)

    @app.get("/api/workspaces/{wid}/creatives")
    def creative_list(workspace=Depends(scoped), db=Depends(get_db)):
        from sqlalchemy.orm import load_only

        assets = db.scalars(select(CreativeAsset).where(CreativeAsset.workspace_id==workspace.id)
                            .options(load_only(CreativeAsset.id,CreativeAsset.name,CreativeAsset.kind,
                                               CreativeAsset.created_at,CreativeAsset.observations))
                            .order_by(CreativeAsset.created_at.desc()).limit(50))
        return [creative_view(item) for item in assets]

    @app.post("/api/workspaces/{wid}/creatives/copy")
    def creative_copy(payload: CreativeCopy, workspace=Depends(scoped), db=Depends(get_db)):
        raw = payload.text.encode()
        return stored_asset(db,workspace,raw,"copy",lambda:(raw,"text/plain","copy",payload.name,None,
                            {**creatives.copy_evidence(payload.text),"copy":payload.text}))

    @app.post("/api/workspaces/{wid}/creatives")
    def creative_upload(file: UploadFile=File(...), start_ms:int=0,end_ms:int=3000,
                        workspace=Depends(scoped),db=Depends(get_db)):
        filename = str(file.filename or "creative").replace("\\","/").split("/")[-1][:140]
        raw = file.file.read(ingestion.MAX_BYTES+1)
        if not raw or len(raw)>ingestion.MAX_BYTES:
            fail(422,"Upload an image or MP4 up to 5 MB.")
        video = filename.lower().endswith(".mp4")

        def inspect():
            if video:
                poster, observed = creatives.video_evidence(raw,start_ms,end_ms)
                return raw,"video/mp4","video",filename,poster,observed
            cleaned,mime,observed=creatives.image_evidence(raw)
            return cleaned,mime,"image",filename,cleaned,observed

        try:
            return stored_asset(db,workspace,raw,f"video:{start_ms}:{end_ms}" if video else "image",inspect)
        except (ValueError, subprocess.TimeoutExpired) as exc:
            fail(422,str(exc) if isinstance(exc,ValueError) else "The time-bounded video inspection could not complete.")

    @app.get("/api/workspaces/{wid}/creatives/{asset_id}/content")
    def creative_content(asset_id: str, poster: bool=False, workspace=Depends(scoped), db=Depends(get_db)):
        item = db.scalar(select(CreativeAsset).where(CreativeAsset.workspace_id==workspace.id,CreativeAsset.id==asset_id))
        if not item or (poster and item.poster is None):
            fail(404,"Creative evidence not found.")
        return Response(item.poster if poster else item.original,media_type="image/jpeg" if poster else item.mime,
                        headers={"Content-Security-Policy":"default-src 'none'; sandbox"})

    @app.get("/api/workspaces/{wid}/ai-settings")
    def ai_settings(workspace=Depends(scoped),db=Depends(get_db)):
        return ai_ledger.describe(db,workspace.id,provider_factory)

    @app.put("/api/workspaces/{wid}/ai-settings")
    def ai_update(payload: AIInput,workspace=Depends(scoped),db=Depends(get_db)):
        if payload.mode=="openai" and not payload.consent:
            fail(422,"OpenAI requires explicit permission to send the question and selected evidence.")
        try:
            ai_ledger.configure(db,workspace.id,payload)
        except ValueError as exc:
            fail(422,str(exc))
        return ai_ledger.describe(db,workspace.id,provider_factory)

    @app.get("/api/workspaces/{wid}/evaluation-summary")
    def evaluation_summary(segment:str | None=None,workspace=Depends(scoped),db=Depends(get_db)):
        _,_,data=inspect_data(db,workspace,segment)
        runs=list(db.scalars(select(AgentRun).where(AgentRun.workspace_id==workspace.id)
                            .order_by(AgentRun.created_at.desc()).limit(100)))
        results=[run.result for run in runs]
        def total(metric):
            return sum(value.get("model_usage",{}).get(metric,0) for value in results)
        records=[value for value in results if value.get("latency_ms") is not None]
        decisions=dict(db.execute(select(ManagerReview.decision,func.count()).where(ManagerReview.workspace_id==workspace.id)
                                  .group_by(ManagerReview.decision)).all())
        kept=decisions.get("approved",0)+decisions.get("implemented",0)
        assessed=kept+decisions.get("rejected",0)
        checks=data["evaluation"]
        return {"checks":checks,"run_count":len(results),"fallbacks":sum(bool(value.get("fallback_reason")) for value in results),
                "numeric_verified":sum(item["status"]=="verified_correct" for key,item in checks.items() if "arithmetic" in key),
                "unsupported_claim_oracle":{"status":"insufficient_coverage","executed":False},
                "extraction_accuracy":{"status":"insufficient_coverage","executed":False},
                "attempts":total("attempted"),"schema_valid":total("schema_valid"),
                "accepted":total("accepted"),"rejected":total("rejected"),"contributions":total("contributions"),
                "metered_usd":ai_ledger.dollars(total("cost_micros")),"unmetered_attempts":total("unmetered_attempts"),
                "average_cost_usd":str(total("cost_micros")/1_000_000/len(records)) if records else None,
                "average_latency_ms":round(sum(value["latency_ms"] for value in records)/len(records)) if records else None,
                "manager_decisions":decisions,"accepted_reviews":kept,"assessed_reviews":assessed}

    @app.get("/api/workspaces/{wid}/diagnostics")
    def diagnostic_report(segment: str | None=None,days:int=14,workspace=Depends(scoped),db=Depends(get_db)):
        if not 1<=days<=90:
            fail(422,"Choose between 1 and 90 days.")
        _,goals,data,records=inspect_data(db,workspace,segment,include_records=True)
        return {"currency":data["currency"],"as_of":data["as_of"],"segment":data["segment"],
                "performance":diagnostics.comparison(records,days,goals.gross_margin),
                "quality":diagnostics.quality([r for r in records if r["date"]>=data["start"]],data),
                "creative":diagnostics.delivery_signals(records,data,days),
                "risks":diagnostics.risk_indicators(records,data,goals)}

    @app.get("/api/workspaces/{wid}/analyst")
    def analyst_history(workspace=Depends(scoped), db=Depends(get_db)):
        runs = db.scalars(select(AgentRun).where(AgentRun.workspace_id == workspace.id).order_by(AgentRun.created_at.desc()).limit(30))
        return [{"id": run.id, "question": run.question, **run.result} for run in runs]

    @app.post("/api/workspaces/{wid}/analyst")
    def analyst(payload: Question, workspace=Depends(scoped), db=Depends(get_db)):
        prior=None
        cutoff=None
        segment=payload.segment
        if payload.previous_run_id:
            parent=db.scalar(select(AgentRun).where(AgentRun.workspace_id==workspace.id,AgentRun.id==payload.previous_run_id))
            if parent is None:
                fail(404,"Previous investigation is unavailable in this workspace.")
            prior_segment=parent.result.get("segment")
            if payload.segment is not None and prior_segment!=payload.segment:
                fail(409,"Start a new investigation when changing reporting segment.")
            if parent.dataset_version!=workspace.dataset_version:
                fail(409,"The dataset changed. Start a new investigation to use current evidence.")
            segment=prior_segment
            prior={**(parent.result.get("context") or {}),"previous_question":parent.question}
            cutoff=date.fromisoformat(parent.result["as_of"]) if parent.result.get("as_of") else None
        profile,goals,data,records=inspect_data(db,workspace,segment,cutoff=cutoff,include_records=True)
        config=ai_ledger.config_for(db,workspace.id)
        provider=None
        unavailable=None
        if config and config.mode!="offline":
            try:
                if config.mode=="openai" and not config.consent:
                    raise ProviderError("workspace_consent_required")
                provider=provider_factory(config.mode)
            except ProviderError as exc:
                unavailable=exc.status
        result=run_analyst(db,workspace.id,workspace.dataset_version,profile,goals,data,records,
                           payload.question,prior,provider,unavailable)
        result["previous_run_id"]=payload.previous_run_id
        run=AgentRun(workspace_id=workspace.id,dataset_version=workspace.dataset_version,question=payload.question,result=result)
        db.add(run)
        db.commit()
        return {"id":run.id,"question":run.question,**result}

    @app.post("/api/workspaces/{wid}/experiments/design")
    def experiment(payload: ExperimentInput, workspace=Depends(scoped)):
        return design_experiment(payload, Goals.model_validate(workspace.goals))

    @app.get("/api/workspaces/{wid}/report.csv")
    def download_report(workspace=Depends(scoped), db=Depends(get_db), segment: str | None = None, days: int = 30):
        if not 1 <= days <= 365:
            fail(422, "Choose a period of 1 to 365 days.")
        _, _, info = inspect_data(db, workspace, segment, days)
        out = io.StringIO(newline="")
        write = csv.writer(out)
        write.writerow(["campaign", "platform", "currency", "start", "end", "spend", "revenue", "outcomes", "cpa", "roas"])
        for item in info["campaigns"]:
            name = item["name"]
            if name.lstrip().startswith(("=", "+", "-", "@", "\t", "\r", "\n")):
                name = "'" + name
            write.writerow([name, item["platform"], item["currency"], info["start"], info["end"],
                           *[item["metrics"][field]["value"] for field in ("spend", "revenue", "outcomes", "cpa", "roas")]])
        return Response(out.getvalue(), media_type="text/csv; charset=utf-8",
                        headers={"Content-Disposition": 'attachment; filename="adwise-campaign-report.csv"'})

    @app.get("/api/demo.csv")
    def demo_download():
        return Response(demo.demo_csv(), media_type="text/csv; charset=utf-8",
                        headers={"Content-Disposition": 'attachment; filename="adwise-synthetic-demo.csv"'})

    @app.get("/api/template.csv")
    def template():
        return Response(",".join(demo.TEMPLATE_HEADERS) + "\r\n", media_type="text/csv; charset=utf-8",
                        headers={"Content-Disposition": 'attachment; filename="adwise-import-template.csv"'})

    return app


app = create_app()
