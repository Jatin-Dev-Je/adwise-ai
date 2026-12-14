import csv
from datetime import date,timedelta
from decimal import Decimal
from io import StringIO
import json
from pathlib import Path
import pytest
from test_adwise import setup, preview, confirm

FIXTURES=Path(__file__).parent/"fixtures"


def upload_cases(client,base,cases,field,event,currency,window,settled):
    today=date.today()
    date_value=(today-timedelta(days=5)).isoformat()
    target=StringIO()
    writer=csv.writer(target)
    writer.writerow(["date","campaign","campaign id","platform","currency","amount spent","clicks","impressions",field,
                     "attributed revenue","conversion event","attribution window","reporting status","available on"])
    for index,(name,spend,orders,revenue) in enumerate(cases):
        writer.writerow([date_value,name,"organic-"+str(index),"meta",currency,spend,2500 if orders==0 else 200,10000,
                         orders,revenue,event,window,"settled" if settled else "pending",
                         date_value if settled else (today+timedelta(days=2)).isoformat()])
    return target.getvalue().encode()


@pytest.mark.parametrize("company",json.loads((FIXTURES/"business_matrix.json").read_text(encoding="utf-8")),
                         ids=lambda company:company["industry"])
def test_unfamiliar_business_end_to_end(setup,company):
    client,_,_=setup
    profile={"name":company["name"],"industry":company["industry"],"currency":company["currency"],"objective":company["goal"]}
    goals={"target_cpa":company["target_cpa"],"target_roas":company.get("target_roas"),"remaining_budget":"3000",
           "gross_margin":".55","minimum_conversions":company["minimum"],"restrictions":company.get("restrictions","")}
    created=client.post("/api/workspaces",json={"profile":profile,"goals":goals})
    assert created.status_code==201
    base="/api/workspaces/"+created.json()["id"]
    raw=upload_cases(client,base,company["rows"],company["family"],company["event"],company["currency"],company["window"],company["settled"])
    staged=preview(client,base,raw)
    assert confirm(client,base,staged).status_code==200
    assert preview(client,base,raw)["id"]==staged["id"]
    analysis=client.get(base+"/analysis").json()
    if not company["settled"]:
        assert analysis["rows"]==0 and analysis["delayed_rows"]==2
        assert analysis["metrics"]["outcomes"]["value"] is None
    else:
        assert sorted(row["kind"] for row in analysis["recommendations"])==company["expect"]
        assert analysis["metrics"]["spend"]["value"]==sum(c[1] for c in company["rows"])
        rec=analysis["recommendations"][0]
        assert client.put(base+"/recommendations/"+rec["id"],json={"decision":"review"}).status_code==200
    result=client.post(base+"/plan",json={"budget":"1000"})
    assert result.status_code==200,result.text
    if company.get("restrictions") or not company["settled"]:
        assert result.json()["status"]=="hold"
    answer=client.post(base+"/analyst",json={"question":"Which campaigns should I review for wasted spend?"})
    assert answer.status_code==200 and answer.json()["mode"]=="local"
    report=client.get(base+"/report.csv")
    assert report.status_code==200 and "campaign,platform,currency" in report.text


def test_heldout_cooperative_fixture(setup):
    client,_,_=setup
    company=json.loads((FIXTURES/"heldout_business.json").read_text(encoding="utf-8"))
    created=client.post("/api/workspaces",json={"profile":{"name":company["name"],**company["profile"]},"goals":company["goals"]})
    base="/api/workspaces/"+created.json()["id"]
    batches=[(row["name"],row["spend"],row["outcomes"],row["revenue"]) for row in company["events"]]
    raw=upload_cases(client,base,batches,"conversions","qualified paid reservation","CAD","7 day click",True)
    assert confirm(client,base,preview(client,base,raw)).status_code==200
    plan=client.post(base+"/plan",json={"budget":"2100"}).json()
    expected=company["expect"]
    assert [row["name"] for row in plan["allocations"]]==[expected["allocation_name"]]
    assert Decimal(plan["funded"])==Decimal(expected["funded"]) and Decimal(plan["unallocated"])==Decimal(expected["unallocated"])
