import uuid

from fastapi.testclient import TestClient

from app import budgets, main
from app.main import app
from app.providers import MockProvider

client = TestClient(app)
AUTH = {"Authorization": "Bearer demo-key"}
PAYLOAD = {
    "model": "mock-1",
    "messages": [{"role": "user", "content": "hello gateway"}],
}


def fresh_team(monkeypatch):
    team = f"test-{uuid.uuid4().hex[:8]}"
    key = f"key-{team}"
    monkeypatch.setitem(main.API_KEYS, key, team)
    return team, {"Authorization": f"Bearer {key}"}


def test_health():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_chat_completion():
    response = client.post("/v1/chat/completions", json=PAYLOAD, headers=AUTH)
    assert response.status_code == 200
    data = response.json()
    assert data["provider"] == "mock-primary"
    assert data["choices"][0]["message"]["content"] == "mock response: hello gateway"
    assert data["usage"]["total_tokens"] == 6


def test_missing_messages_rejected():
    response = client.post(
        "/v1/chat/completions", json={"model": "mock-1"}, headers=AUTH
    )
    assert response.status_code == 422


def test_missing_api_key_rejected():
    response = client.post("/v1/chat/completions", json=PAYLOAD)
    assert response.status_code == 401


def test_rate_limit(monkeypatch):
    _, headers = fresh_team(monkeypatch)
    codes = [
        client.post("/v1/chat/completions", json=PAYLOAD, headers=headers).status_code
        for _ in range(7)
    ]
    assert codes == [200] * 5 + [429] * 2


def test_fallback_to_backup(monkeypatch):
    _, headers = fresh_team(monkeypatch)
    monkeypatch.setattr(
        main,
        "PROVIDERS",
        [MockProvider("primary", fail=True), MockProvider("backup")],
    )
    response = client.post("/v1/chat/completions", json=PAYLOAD, headers=headers)
    assert response.status_code == 200
    assert response.json()["provider"] == "backup"


def test_all_providers_fail(monkeypatch):
    _, headers = fresh_team(monkeypatch)
    monkeypatch.setattr(
        main,
        "PROVIDERS",
        [MockProvider("primary", fail=True), MockProvider("backup", fail=True)],
    )
    response = client.post("/v1/chat/completions", json=PAYLOAD, headers=headers)
    assert response.status_code == 502


def test_budget_exceeded(monkeypatch):
    team, headers = fresh_team(monkeypatch)
    monkeypatch.setitem(budgets.TEAM_BUDGETS, team, 5)
    budgets.record_usage(team, 6)
    response = client.post("/v1/chat/completions", json=PAYLOAD, headers=headers)
    assert response.status_code == 402




def test_metrics_endpoint():
    response = client.get("/metrics")
    assert response.status_code == 200
    assert "llm_gateway_requests_total" in response.text