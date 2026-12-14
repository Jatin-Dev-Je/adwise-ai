from datetime import date, timedelta
from io import BytesIO
from copy import deepcopy
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from openpyxl import Workbook

from app.contracts import Goals
from app.evaluate import evaluate_plan
from app.main import create_app

TODAY = date.today()
EARLIER = (TODAY - timedelta(days=4)).isoformat()
FUTURE = (TODAY + timedelta(days=10)).isoformat()
HEADER = "date,platform,campaign_id,campaign_name,currency,spend,purchases,revenue,attribution_window,conversion_event,reporting_status,clearance_status,available_on"
SETTINGS = {"profile":{"name":"Aster Pantry","currency":"INR"},
            "goals":{"remaining_budget":"50000","monthly_budget":"100000","target_roas":"2",
                     "target_cpa":"550","minimum_conversions":5,"maximum_increase_pct":50,
                     "requires_creative_approval":True}}


@pytest.fixture
def setup(tmp_path):
    app = create_app("sqlite:///" + (tmp_path / "test.sqlite").as_posix())
    with TestClient(app) as first, TestClient(app) as second:
        first.post("/api/session").raise_for_status()
        second.post("/api/session").raise_for_status()
        created = first.post("/api/workspaces", json=SETTINGS)
        assert created.status_code == 201, created.text
        yield first, second, "/api/workspaces/" + created.json()["id"]


def csv_rows(*rows):
    return (HEADER+"\r\n"+"\r\n".join(",".join(row) for row in rows)).encode()


def row(name="Granola Search", spend="10000", orders="40", revenue="44000", clearance="approved",
        currency="INR", window="7-day click", published=EARLIER, campaign="g1"):
    return (EARLIER,"google",campaign,name,currency,spend,orders,revenue,window,"purchase","settled",clearance,published)


def preview(client, base, raw, filename="report.csv"):
    response = client.post(base+"/imports/preview",files={"file":(filename,raw)})
    assert response.status_code == 200, response.text
    return response.json()


def confirm(client, base, staged, overrides=None):
    mapping = {key: item["column"] for key, item in staged["suggested_mapping"].items()}
    if overrides:
        mapping.update(overrides)
    return client.post(base+"/imports/"+staged["id"]+"/confirm",json={"mapping":mapping})


def test_import_analysis_recommendations_plan_report_and_rollback(setup):
    client, _, base = setup
    raw = csv_rows(row(), row(name="High cost video", orders="10", revenue="10000", campaign="g2"),
                   row(name="Missing approval", clearance="", campaign="g3"))
    staged = preview(client, base, raw)
    assert confirm(client,base,staged,{"spend":"unknown"}).status_code == 422
    accepted = confirm(client, base, staged)
    assert accepted.json()["inserted"] == 3
    assert preview(client,base,raw)["id"] == staged["id"]
    assert confirm(client,base,staged).json()["dataset_version"] == 1
    data = client.get(base+"/analysis").json()
    assert data["metrics"]["spend"]["value"] == 30000
    assert data["metrics"]["cpa"]["value"] == pytest.approx(333.3333333)
    assert {rec["kind"] for rec in data["recommendations"]} == {"scale","reduce","review"}
    plan = client.post(base+"/plan",json={"budget":"4500"})
    assert plan.status_code == 200, plan.text
    result = plan.json()
    assert Decimal(result["funded"]) == Decimal("4500")
    assert [item["name"] for item in result["allocations"]] == ["Granola Search"]
    assert result["evaluation"]["budget"]["status"] == "verified_correct"
    assert result["allocations"][0]["binding"] == ["Usable budget exhausted"]
    blocked = client.post(base+"/plan",json={"budget":"4500","minimum_orders":999}).json()
    assert blocked["status"] == "hold" and Decimal(blocked["unallocated"]) == 4500
    report = client.get(base+"/report.csv")
    assert report.status_code == 200 and "High cost video" in report.text
    removed = client.post(base+"/imports/"+staged["id"]+"/rollback")
    assert removed.json()["status"] == "rolled_back"
    assert client.get(base+"/analysis").json()["rows"] == 0


def test_missing_future_and_incompatible_views(setup):
    client, _, base = setup
    raw = csv_rows(row(), row(name="US prospecting",currency="USD",campaign="g2"),
                   row(name="Try 1 day",window="1-day click",campaign="g3"),
                   row(name="Future report",published=FUTURE,campaign="g4"),
                   row(name="Incomplete cohort",orders="",campaign="g5"))
    assert confirm(client,base,preview(client,base,raw)).status_code == 200
    response = client.get(base+"/analysis").json()
    assert response["delayed_rows"] == 1
    assert len(response["segments"]) == 3
    assert response["metrics"]["outcomes"]["value"] is None
    assert "Future report" not in {campaign["name"] for campaign in response["campaigns"]}
    assert response["metrics"]["spend"]["value"] == 20000


def test_xlsx_and_indian_amounts(setup):
    client, _, base = setup
    book = Workbook()
    book.active.append(HEADER.split(","))
    book.active.append(row(spend="₹1,00,000"))
    target = BytesIO()
    book.save(target)
    staged = preview(client,base,target.getvalue(),"report.xlsx")
    response = confirm(client,base,staged)
    assert response.status_code == 200, response.text
    assert client.get(base+"/analysis").json()["metrics"]["spend"]["value"] == 100000


def test_overlap_conflict_and_external_tenant_boundaries(setup):
    client, other, base = setup
    staged = preview(client,base,csv_rows(row(name="=formula")))
    assert confirm(client,base,staged).status_code == 200
    assert "'=formula" in client.get(base+"/report.csv").text
    conflict = confirm(client,base,preview(client,base,csv_rows(row(spend="9000"))))
    assert conflict.status_code == 409
    assert other.get(base+"/analysis").status_code == 404
    assert other.get(base+"/imports/"+staged["id"]+"/original").status_code == 404
    assert other.get(base+"/analyst").status_code == 404
    rec = client.get(base+"/analysis").json()["recommendations"][0]
    assert other.put(base+"/recommendations/"+rec["id"],json={"decision":"approved"}).status_code == 404
    assert client.put(base+"/recommendations/"+rec["id"],json={"decision":"approved"}).json()["external_action"] is False
    assert client.post(base+"/plan",headers={"Origin":"https://example.org"},json={"budget":"10"}).status_code == 403


def test_evaluator_detects_mutated_plan(setup):
    client, _, base = setup
    assert confirm(client,base,preview(client,base,csv_rows(row()))).status_code == 200
    response = client.get(base+"/analysis").json()
    plan = client.post(base+"/plan",json={"budget":"2000"}).json()
    mutated = deepcopy(plan)
    mutated["allocations"][0]["amount"] = "3000"
    mutated["allocations"][0]["evidence_ids"] = ["fabricated"]
    mutated["currency"] = "USD"
    verdict = evaluate_plan(mutated,response["campaigns"],Goals.model_validate(SETTINGS["goals"]),Decimal("2000"))
    assert verdict["budget"]["status"] == verdict["currency"]["status"] == verdict["evidence_linkage"]["status"] == "verified_violation"
    assert verdict["optimality"]["executed"] is False


def test_offline_analyst_and_experiment(setup):
    client, _, base = setup
    assert confirm(client,base,preview(client,base,csv_rows(row()))).status_code == 200
    result = client.post(base+"/analyst",json={"question":"Which campaign should I scale?"}).json()
    assert result["rows"] and result["model_calls"] == 0
    assert result["tool_events"][-1]["tool"] == "verify_evidence"
    design = client.post(base+"/experiments/design",json={"question":"Does copy improve conversions?",
        "change":"opening copy","baseline":".05","minimum_effect":".02","unit_cost":"2",
        "daily_capacity":500,"reporting_days":2,"available_days":1,"budget":"10000"}).json()
    assert design["sample_per_arm"] > 0 and design["fits_deadline"] is False
