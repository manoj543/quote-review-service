import json

import httpx
import pytest
from fastapi.testclient import TestClient
from langchain_groq import ChatGroq

from app import main
from app.workflow import build_workflow



@pytest.fixture
def client(monkeypatch):
    monkeypatch.setenv("SERVICE_API_KEY", "demo")
    with TestClient(main.app) as client:
        yield client


def test_public_health_and_protected_review(client):
    assert client.get("/healthz").json()["status"] == "ok"
    assert client.post("/comparisons", json=main.example).status_code == 401


def test_duplicate_supplier(client):
    body = dict(main.example, quotes=[main.example["quotes"][0]] * 2)
    assert client.post("/comparisons", json=body, headers={"X-Service-Key": "demo"}).status_code == 422


@pytest.mark.parametrize("deadline,leaders", [(10, ["Deccan IT"]), (1, []), (14, ["Metro Supply"])])
def test_full_review(client, monkeypatch, deadline, leaders):
    inspected = []
    def groq_reply(request):
        payload = json.loads(request.content)
        names = {t["function"]["name"] for t in payload["tools"]}
        last = payload["messages"][-1]
        message = {"role": "assistant", "content": "Ask the supplier to confirm warranty coverage."}
        if "read_terms" in names:
            if last["role"] == "tool":
                inspected.append(last["content"])
            else:
                message.update(content=None, tool_calls=[{"id":"call_terms", "type":"function",
                    "function":{"name":"read_terms","arguments":"{}"}}])
        return httpx.Response(200, json={
            "id":"test", "object":"chat.completion", "created":1, "model":"test",
            "choices":[{"index":0, "message":message,
                        "finish_reason":"tool_calls" if "tool_calls" in message else "stop"}]})

    model = ChatGroq(api_key="offline", model="llama-3.3-70b-versatile",
                     http_client=httpx.Client(trust_env=False),
                     http_async_client=httpx.AsyncClient(transport=httpx.MockTransport(groq_reply)))
    monkeypatch.setattr(main, "workflow", lambda: build_workflow(model))
    response = client.post("/comparisons", json=dict(main.example, deadline_days=deadline),
                           headers={"X-Service-Key":"demo"})
    assert response.status_code == 200, response.text
    result = response.json()
    assert result["lowest_on_time"] == leaders
    assert {o["supplier"]: o["total_inr"] for o in result["offers"]} == {
        "Deccan IT":"62500.00", "Metro Supply":"59300.00"}
    assert inspected == [q["terms"] for q in main.example["quotes"]]
    assert len(result["supplier_reviews"]) == 2
    assert result["buyer_brief"]


def test_equal_on_time_offers_have_equal_totals():
    from app.domain import Comparison, rank

    body = dict(main.example)
    first = main.example["quotes"][0]
    body["quotes"] = [first, dict(first, supplier="Second supplier")]
    offers = rank(Comparison.model_validate(body))
    assert offers[0].meets_deadline and offers[1].meets_deadline
    assert offers[0].total_inr == offers[1].total_inr
