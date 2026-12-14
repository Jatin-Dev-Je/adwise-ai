"""Workspace-scoped reservations, usage events and validated step cache."""
from __future__ import annotations

from decimal import Decimal
import hashlib
import json
import time

from sqlalchemy import func, select, update
from sqlalchemy.exc import IntegrityError

from .providers import PROMPT_VERSION, ProviderError
from .store import AIConfig, AICache, AIUsage

LIMIT = 1_000_000
MAX_TURN_ATTEMPTS = 6


def micros(dollars):
    return int(Decimal(dollars)*LIMIT)


def dollars(amount):
    return format(Decimal(amount)/LIMIT,".6f")


def config_for(db,wid):
    return db.get(AIConfig,wid)


def describe(db,wid,provider_factory):
    config=config_for(db,wid)
    modes={}
    for name in ("openai","ollama"):
        try:
            provider=provider_factory(name)
            modes[name]={"status":"configured_unverified","model":provider.model}
        except ProviderError as exc:
            modes[name]={"status":exc.status,"model":None}
    counts=db.execute(select(AIUsage.status,func.count()).where(AIUsage.workspace_id==wid)
                      .group_by(AIUsage.status)).all()
    successes=db.scalars(select(AIUsage).where(AIUsage.workspace_id==wid,
         AIUsage.status.in_(("accepted","completed","empty"))).order_by(AIUsage.created_at.desc()).limit(10)).all()
    for item in successes:
        if modes.get(item.mode,{}).get("model")==item.model:
            modes[item.mode]["status"]="response_recorded"
    usage=db.execute(select(func.coalesce(func.sum(AIUsage.input_tokens),0),func.coalesce(func.sum(AIUsage.output_tokens),0),
         func.coalesce(func.sum(AIUsage.reasoning_tokens),0)).where(AIUsage.workspace_id==wid)).one()
    return {"mode":config.mode if config else "offline","consent":config.consent if config else False,
            "budget_usd":dollars(config.limit_micros if config else 0),
            "spent_usd":dollars(config.spent_micros if config else 0),
            "reserved_usd":dollars(config.reserved_micros if config else 0),"providers":modes,
            "usage":{"attempts":sum(count for _,count in counts),"outcomes":dict(counts),
                     "input_tokens":usage[0],"output_tokens":usage[1],"reasoning_tokens":usage[2]}}


def configure(db,wid,requested):
    config=config_for(db,wid)
    if config is None:
        config=AIConfig(workspace_id=wid)
        db.add(config)
        try:
            db.commit()
        except IntegrityError:
            db.rollback()
    # Compare-and-update protects an active reservation during a settings edit.
    result=db.execute(update(AIConfig).where(AIConfig.workspace_id==wid,
            AIConfig.spent_micros+AIConfig.reserved_micros<=micros(requested.budget_usd))
        .values(mode=requested.mode,consent=requested.consent,limit_micros=micros(requested.budget_usd)))
    if not result.rowcount:
        db.rollback()
        raise ValueError("Budget cannot be below billed and unresolved reservations.")
    db.commit()


def key_for(wid, provider, packet):
    raw=json.dumps([wid,provider.mode,provider.model,PROMPT_VERSION,packet],sort_keys=True,separators=(",",":"))
    return hashlib.sha256(raw.encode()).hexdigest()


def cached(db,wid,key):
    return db.scalar(select(AICache).where(AICache.workspace_id==wid,AICache.id==key))


def save_cache(db,wid,key,step):
    if not cached(db,wid,key):
        db.add(AICache(workspace_id=wid,id=key,step=step.model_dump(mode="json")))
        try:
            db.commit()
        except IntegrityError:
            db.rollback()


def reserve(db,wid,provider,quoted):
    filters=[AIConfig.workspace_id==wid,AIConfig.mode==provider.mode,
             AIConfig.spent_micros+AIConfig.reserved_micros+quoted<=AIConfig.limit_micros]
    if provider.mode=="openai":
        filters.append(AIConfig.consent.is_(True))
    updated=db.execute(update(AIConfig).where(*filters)
                       .values(reserved_micros=AIConfig.reserved_micros+quoted))
    if not updated.rowcount:
        db.rollback()
        raise ProviderError("workspace_budget_or_consent")
    usage=AIUsage(workspace_id=wid,mode=provider.mode,model=provider.model,
                  reserved_micros=quoted,status="reserved")
    db.add(usage)
    db.commit()
    return usage.id


def reconcile(db,usage_id,cost,response,status,started):
    row=db.get(AIUsage,usage_id)
    if not row or row.status!="reserved":
        return
    row.status=status if cost is not None else status+"_unmetered"
    row.latency_ms=round((time.monotonic()-started)*1000)
    if response:
        row.input_tokens=response.input_tokens
        row.output_tokens=response.output_tokens
        row.reasoning_tokens=response.reasoning_tokens
    if cost is not None:
        row.cost_micros=cost
        db.execute(update(AIConfig).where(AIConfig.workspace_id==row.workspace_id)
                   .values(reserved_micros=AIConfig.reserved_micros-row.reserved_micros,
                           spent_micros=AIConfig.spent_micros+cost))
    db.commit()
