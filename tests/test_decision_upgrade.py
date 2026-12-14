from datetime import date,timedelta
from decimal import Decimal as D
from pathlib import Path
import json

import httpx
import pytest
from fastapi.testclient import TestClient

from app import providers
from app.main import create_app
from test_adwise import setup, csv_rows, row, confirm, preview, SETTINGS


def at(day,spend,orders,revenue,*,campaign,name):
    base=row(name=name,spend=str(spend),orders=str(orders),revenue=str(revenue),published=day,campaign=campaign)
    return (day,)+base[1:]


def history():
    end=date.today()-timedelta(days=3)
    rows=[]
    for i in range(31):
        day=(end-timedelta(days=30-i)).isoformat()
        rows.extend([at(day,5000,30,20000,campaign="a",name="Strong Home Search"),
                     at(day,5000,18 if i<17 else 5,10000 if i<17 else 2500,
                        campaign="b",name="Weak Prospecting")])
    return csv_rows(*rows)


def test_follow_up_preserves_period_and_uses_real_transfer(setup):
    client,other,base=setup
    settings={**SETTINGS,"goals":{**SETTINGS["goals"],"maximum_increase_pct":25}}
    assert client.put(base+"/settings",json=settings).status_code==200
    assert confirm(client,base,preview(client,base,history())).status_code==200
    first=client.post(base+"/analyst",json={"question":"Why did ROAS drop over the last 14 days?"}).json()
    block=first["blocks"][0]["result"]
    assert block["changes"]["roas"]["previous"]==3
    assert first["missing"]==[]
    assert "missing_counts" in first["blocks"][1]["result"]
    assert block["changes"]["roas"]["current"]==2.25
    assert sum(row["delta_roas"] for row in block["decomposition"])==pytest.approx(-.75)
    second=client.post(base+"/analyst",json={"question":"Which campaign contributed most to that decline?","previous_run_id":first["id"]}).json()
    assert second["context"]["period_days"]==14
    assert second["context"]["focused_campaign"]==block["contributors"][0]["key"]
    last=client.post(base+"/analyst",json={"question":"What happens if I move ₹20,000 from that campaign to my best-performing campaign?","previous_run_id":second["id"]}).json()
    plan=last["blocks"][0]["result"]
    assert plan["donor"]=="Weak Prospecting"
    assert D(plan["amount_allocated"])==17500 and plan["incremental_workspace_spend"]=="0"
    assert plan["forecast_period"]==block["coverage"]["current_period"]
    assert D(plan["retained_by_donor"])==2500
    assert plan["net_outcome_change"]>0 and plan["verification"]["budget"]["status"]=="verified_correct"
    own=other.post("/api/session").json()["workspaces"][0]["id"]
    assert other.post(f"/api/workspaces/{own}/analyst",json={"question":"Continue from it","previous_run_id":first["id"]}).status_code==404


def draft(tool=None,*,action="tool",ids=None,campaign=None):
    return {"action":action,"tool":tool,"period_days":None,"campaign_key":campaign,"target_campaign_key":None,
            "amount":None,"evidence_id":None,"result_ids":ids or []}


class MockProvider:
    mode="openai"
    model="test-plugin"
    def __init__(self):
        self.packets=[]
    def quote(self,packet):
        return 3000
    def complete(self,packet,timeout):
        self.packets.append(packet)
        feedback=packet["validation_feedback"]
        seen=[v["tool"] for v in packet["available_results"]]
        if not seen and not feedback:
            step=draft("get_campaign_metrics",campaign="invented-campaign")
        elif not seen:
            step=draft("inspect_data_quality")
        elif "analyse_conversion_funnel" not in seen:
            step=draft("analyse_conversion_funnel")
        else:
            step=draft(action="finish",ids=["result_2","result_1"])
        return providers.Completion(json.dumps(step),100,50,9)
    def cost(self,response):
        return 1000


def test_live_routing_is_mocked_validated_billed_and_cached(tmp_path):
    mock=MockProvider()
    def factory(mode):
        if mode!="openai":
            raise providers.ProviderError("model_not_configured")
        return mock
    app=create_app("sqlite:///"+(tmp_path/"provider.sqlite").as_posix(),provider_factory=factory)
    with TestClient(app) as client:
        wid=client.post("/api/session").json()["workspaces"][0]["id"]
        base=f"/api/workspaces/{wid}"
        assert client.put(base+"/ai-settings",json={"mode":"openai","budget_usd":"0.02"}).status_code==422
        client.post(base+"/analyst",json={"question":"Show the funnel please"}).raise_for_status()
        assert not mock.packets
        denied=client.put(base+"/ai-settings",json={"mode":"openai","consent":True,"budget_usd":"0"})
        denied.raise_for_status()
        result=client.post(base+"/analyst",json={"question":"Funnel with budget at zero"}).json()
        assert result["mode"]=="local" and not mock.packets
        client.put(base+"/ai-settings",json={"mode":"openai","consent":True,"budget_usd":"0.02"}).raise_for_status()
        text={"question":"What is my link-click funnel?"}
        result=client.post(base+"/analyst",json=text).json()
        assert result["mode"]=="openai"
        assert result["model_usage"]["attempted"]==4 and result["model_usage"]["rejected"]==1
        assert result["blocks"][0]["tool"]=="analyse_conversion_funnel"
        assert mock.packets[1]["validation_feedback"]
        assert mock.packets[-1]["available_results"][1]["result"]["link_clicks"]>0
        usage=client.get(base+"/ai-settings").json()
        assert D(usage["spent_usd"])==D(".004") and D(usage["reserved_usd"])==0
        assert usage["usage"]["reasoning_tokens"]==36
        repeat=client.post(base+"/analyst",json=text).json()
        assert repeat["model_usage"]["cached"]>=2
        assert repeat["model_usage"]["attempted"]==1


def test_openai_and_ollama_request_shapes_on_mock_transport(monkeypatch):
    monkeypatch.setenv("ADWISE_OPENAI_INPUT_USD_PER_1M","1")
    monkeypatch.setenv("ADWISE_OPENAI_OUTPUT_USD_PER_1M","8")
    def response(req):
        body=json.loads(req.content)
        if req.url.host=="api.openai.com":
            assert body["store"] is False and body["text"]["format"]["strict"] is True
            assert req.url.path=="/v1/responses"
            return httpx.Response(200,json={"output":[{"type":"message","content":[{"type":"output_text","text":"{}"}]}],
                                           "usage":{"input_tokens":20,"output_tokens":30}})
        assert req.url.path=="/api/chat" and body["stream"] is False
        assert body["format"]["additionalProperties"] is False
        return httpx.Response(200,json={"message":{"content":"{}"},"prompt_eval_count":5,"eval_count":7})
    with httpx.Client(transport=httpx.MockTransport(response)) as client:
        openai=providers.HTTPProvider("openai","test",client)
        assert openai.cost(openai.complete({"test":True},1))==260
        ollama=providers.HTTPProvider("ollama","test",client)
        assert ollama.quote({})==0 and ollama.complete({"test":True},1).output_tokens==7


def test_joint_plan_fixed_alternatives_and_policy_mutation(setup):
    client,_,base=setup
    assert confirm(client,base,preview(client,base,csv_rows(row(),row(name="Second campaign",campaign="g2",orders="50",revenue="40000")))).status_code==200
    data=client.get(base+"/analysis").json()
    keyed={c["name"]:c["key"] for c in data["campaigns"]}
    a,b=keyed["Granola Search"],keyed["Second campaign"]
    packages=[{"key":"a","legs":{a:"3000"},"exclusive_group":"booking"},
              {"key":"b","legs":{b:"3000"},"exclusive_group":"booking"}]
    base_plan={"budget":"8000","portfolio":{"packages":packages,"minimum_roas":"3.0",
                "shared_caps":[{"name":"shared","campaigns":[a,b],"limit":"3000"}]}}
    solution=client.post(base+"/plan",json=base_plan)
    assert solution.status_code==200,solution.text
    selected=solution.json()
    assert selected["solver"]=="mixed_integer" and selected["selected_packages"]==["b"]
    assert D(selected["funded"])==3000 and selected["evaluation"]["portfolio_rules"]["status"]=="verified_correct"
    base_plan["portfolio"]["minimum_roas"]="3.5"
    assert client.post(base+"/plan",json=base_plan).json()["selected_packages"]==["a"]
    base_plan["minimum_orders"]=50
    assert client.post(base+"/plan",json=base_plan).json()["status"]=="hold"


def test_recommendation_history_keeps_immutable_original_and_observational_followup(setup):
    client,other,base=setup
    assert confirm(client,base,preview(client,base,history())).status_code==200
    data=client.get(base+"/analysis").json()
    action=next(rec for rec in data["recommendations"] if rec["kind"]=="scale")
    url=base+"/recommendations/"+action["id"]
    assert client.put(url,json={"decision":"approved","amount":"4000","reason":"Check volume first"}).status_code==200
    implemented=(date.today()-timedelta(days=13)).isoformat()
    assert client.put(url,json={"decision":"implemented","implemented_on":implemented,"external_conditions":"New price changed"}).status_code==200
    records=client.get(base+"/recommendation-history").json()
    assert len(records)==2
    next_item=next(item for item in records if item["decision"]=="implemented")
    assert next_item["snapshot"]["recommendation"]["id"]==action["id"]
    assert next_item["followup"]["status"]=="observed"
    assert "does not establish" in next_item["followup"]["interpretation"]
    assert other.get(base+"/recommendation-history").status_code==404
