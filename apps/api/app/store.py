from __future__ import annotations

import hashlib
import os
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

from sqlalchemy import (JSON, BigInteger, ForeignKey, Index, Integer, LargeBinary, String,
                        UniqueConstraint, create_engine, event)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, sessionmaker

ROOT = Path(__file__).resolve().parents[3]


def identifier():
    return uuid4().hex


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def digest(value):
    return hashlib.sha256(value).hexdigest()


class Base(DeclarativeBase):
    pass


class BrowserSession(Base):
    __tablename__ = "browser_sessions"
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    created_at: Mapped[str] = mapped_column(String(35), default=now)
    expires_at: Mapped[int] = mapped_column(Integer)


class Workspace(Base):
    __tablename__ = "workspaces"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=identifier)
    owner: Mapped[str] = mapped_column(ForeignKey("browser_sessions.id"), index=True)
    created_at: Mapped[str] = mapped_column(String(35), default=now)
    dataset_version: Mapped[int] = mapped_column(Integer, default=0)
    demo: Mapped[bool] = mapped_column(default=False)
    profile: Mapped[dict] = mapped_column(JSON)
    goals: Mapped[dict] = mapped_column(JSON)


class ImportJob(Base):
    __tablename__ = "import_jobs"
    __table_args__ = (Index("ix_imports_owner_hash", "workspace_id", "digest"),)
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=identifier)
    workspace_id: Mapped[str] = mapped_column(ForeignKey("workspaces.id"), index=True)
    filename: Mapped[str] = mapped_column(String(160))
    digest: Mapped[str] = mapped_column(String(64))
    raw: Mapped[bytes] = mapped_column(LargeBinary)
    status: Mapped[str] = mapped_column(String(20), default="preview")
    created_at: Mapped[str] = mapped_column(String(35), default=now)
    dataset_version: Mapped[int | None] = mapped_column(Integer)
    info: Mapped[dict] = mapped_column(JSON, default=dict)


class Performance(Base):
    __tablename__ = "performance_records"
    __table_args__ = (
        UniqueConstraint("workspace_id", "row_key"),
        Index("ix_perf_workspace_date", "workspace_id", "report_date"),
    )
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=identifier)
    workspace_id: Mapped[str] = mapped_column(ForeignKey("workspaces.id"))
    import_id: Mapped[str] = mapped_column(ForeignKey("import_jobs.id"), index=True)
    row_key: Mapped[str] = mapped_column(String(64))
    report_date: Mapped[str] = mapped_column(String(10))
    available_on: Mapped[str] = mapped_column(String(10))
    payload: Mapped[dict] = mapped_column(JSON)


class Scenario(Base):
    __tablename__ = "budget_scenarios"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=identifier)
    workspace_id: Mapped[str] = mapped_column(ForeignKey("workspaces.id"), index=True)
    name: Mapped[str] = mapped_column(String(100))
    created_at: Mapped[str] = mapped_column(String(35), default=now)
    dataset_version: Mapped[int] = mapped_column(Integer)
    inputs: Mapped[dict] = mapped_column(JSON)
    result: Mapped[dict] = mapped_column(JSON)


class AgentRun(Base):
    __tablename__ = "agent_runs"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=identifier)
    workspace_id: Mapped[str] = mapped_column(ForeignKey("workspaces.id"), index=True)
    created_at: Mapped[str] = mapped_column(String(35), default=now)
    dataset_version: Mapped[int] = mapped_column(Integer)
    question: Mapped[str] = mapped_column(String(500))
    result: Mapped[dict] = mapped_column(JSON)


class ManagerReview(Base):
    __tablename__ = "recommendation_reviews"
    __table_args__ = (UniqueConstraint("workspace_id", "recommendation_id"),)
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=identifier)
    workspace_id: Mapped[str] = mapped_column(ForeignKey("workspaces.id"), index=True)
    recommendation_id: Mapped[str] = mapped_column(String(64))
    decision: Mapped[str] = mapped_column(String(20))
    changed_at: Mapped[str] = mapped_column(String(35), default=now)


class CreativeAsset(Base):
    __tablename__ = "creative_assets"
    __table_args__ = (UniqueConstraint("workspace_id", "digest"),)
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=identifier)
    workspace_id: Mapped[str] = mapped_column(ForeignKey("workspaces.id"), index=True)
    created_at: Mapped[str] = mapped_column(String(35), default=now)
    name: Mapped[str] = mapped_column(String(150))
    digest: Mapped[str] = mapped_column(String(64))
    kind: Mapped[str] = mapped_column(String(12))
    mime: Mapped[str] = mapped_column(String(40))
    original: Mapped[bytes] = mapped_column(LargeBinary)
    poster: Mapped[bytes | None] = mapped_column(LargeBinary)
    observations: Mapped[dict] = mapped_column(JSON)


class AIConfig(Base):
    __tablename__ = "ai_workspace_settings"
    workspace_id: Mapped[str] = mapped_column(ForeignKey("workspaces.id"),primary_key=True)
    mode: Mapped[str] = mapped_column(String(12),default="offline")
    consent: Mapped[bool] = mapped_column(default=False)
    limit_micros: Mapped[int] = mapped_column(BigInteger,default=0)
    spent_micros: Mapped[int] = mapped_column(BigInteger,default=0)
    reserved_micros: Mapped[int] = mapped_column(BigInteger,default=0)


class AIUsage(Base):
    __tablename__ = "ai_usage"
    id: Mapped[str] = mapped_column(String(32),primary_key=True,default=identifier)
    workspace_id: Mapped[str] = mapped_column(ForeignKey("workspaces.id"),index=True)
    created_at: Mapped[str] = mapped_column(String(35),default=now)
    mode: Mapped[str] = mapped_column(String(12))
    model: Mapped[str] = mapped_column(String(100))
    status: Mapped[str] = mapped_column(String(48))
    reserved_micros: Mapped[int] = mapped_column(BigInteger)
    cost_micros: Mapped[int | None] = mapped_column(BigInteger)
    input_tokens: Mapped[int | None] = mapped_column(Integer)
    output_tokens: Mapped[int | None] = mapped_column(Integer)
    reasoning_tokens: Mapped[int | None] = mapped_column(Integer)
    latency_ms: Mapped[int | None] = mapped_column(Integer)


class AICache(Base):
    __tablename__ = "ai_step_cache"
    id: Mapped[str] = mapped_column(String(64),primary_key=True)
    workspace_id: Mapped[str] = mapped_column(ForeignKey("workspaces.id"),index=True)
    step: Mapped[dict] = mapped_column(JSON)


class RecommendationEvent(Base):
    __tablename__ = "recommendation_events"
    id: Mapped[str] = mapped_column(String(32),primary_key=True,default=identifier)
    workspace_id: Mapped[str] = mapped_column(ForeignKey("workspaces.id"),index=True)
    recommendation_id: Mapped[str] = mapped_column(String(64))
    decision: Mapped[str] = mapped_column(String(20))
    created_at: Mapped[str] = mapped_column(String(35),default=now)
    snapshot: Mapped[dict] = mapped_column(JSON)
    details: Mapped[dict] = mapped_column(JSON)


def connect(url=None):
    if not url:
        store = ROOT / "runtime"
        store.mkdir(exist_ok=True)
        url = os.getenv("ADWISE_DATABASE_URL", "sqlite:///" + (store / "adwise.sqlite3").as_posix())
    args = {"check_same_thread": False} if url.startswith("sqlite") else {}
    engine = create_engine(url, connect_args=args, pool_pre_ping=True)
    if args:
        @event.listens_for(engine, "connect")
        def settings(connection, _):
            cursor = connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.execute("PRAGMA busy_timeout=5000")
            cursor.execute("PRAGMA journal_mode=WAL")
            cursor.close()
    return engine, sessionmaker(engine, expire_on_commit=False)
