from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from types import SimpleNamespace

from fastapi.testclient import TestClient
from app import ai_ledger
from app.main import create_app
from app.providers import AIInput,ProviderError
from app.store import connect


def test_reservations_are_atomic_and_uncertain_charges_keep_capacity(tmp_path):
    url="sqlite:///"+(tmp_path/"concurrent.sqlite").as_posix()
    with TestClient(create_app(url)) as client:
        workspace=client.post("/api/session").json()["workspaces"][0]["id"]
        engine,sessions=connect(url)
        try:
            with sessions() as db:
                ai_ledger.configure(db,workspace,AIInput(mode="openai",consent=True,budget_usd=".01"))
            actor=SimpleNamespace(mode="openai",model="mock-reservation-only")
            ready=Barrier(2)
            def reserve():
                with sessions() as db:
                    ready.wait(timeout=5)
                    try:
                        return ai_ledger.reserve(db,workspace,actor,7000)
                    except ProviderError:
                        return None
            with ThreadPoolExecutor(max_workers=2) as pool:
                reservations=list(pool.map(lambda _ : reserve(),range(2)))
            allowed=[value for value in reservations if value is not None]
            assert len(allowed)==1
            with sessions() as db:
                import time
                ai_ledger.reconcile(db,allowed[0],None,None,"transport_failed",time.monotonic())
                assert ai_ledger.config_for(db,workspace).reserved_micros==7000
                try:
                    ai_ledger.reserve(db,workspace,actor,4000)
                except ProviderError as exc:
                    assert exc.status=="workspace_budget_or_consent"
                else:
                    raise AssertionError("An unresolved charge must retain the reservation")
        finally:
            engine.dispose()
