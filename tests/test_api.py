import uuid

from fastapi.testclient import TestClient

from app import main
from app.main import app

client = TestClient(app)
AUTH = {"Authorization": "Bearer demo-key"}
PAYLOAD = {
    "model": "mock-1",
    "messages": [{"role": "user", "content": "hello gateway"}],
}


def test_health():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_chat_completion():
    response = client.post("/v1/chat/completions", json=PAYLOAD, headers=AUTH)
    assert response.status_code == 200
    data = response.json()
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
    team = f"test-{uuid.uuid4().hex[:8]}"
    key = f"key-{team}"
    monkeypatch.setitem(main.API_KEYS, key, team)
    headers = {"Authorization": f"Bearer {key}"}
    codes = [
        client.post("/v1/chat/completions", json=PAYLOAD, headers=headers).status_code
        for _ in range(7)
    ]
    assert codes == [200] * 5 + [429] * 2