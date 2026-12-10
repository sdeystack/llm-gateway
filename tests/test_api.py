from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_health():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_chat_completion():
    response = client.post(
        "/v1/chat/completions",
        json={
            "model": "mock-1",
            "messages": [{"role": "user", "content": "hello gateway"}],
        },
    )
    assert response.status_code == 200
    data = response.json()
    assert data["choices"][0]["message"]["content"] == "mock response: hello gateway"
    assert data["usage"]["total_tokens"] == 6


def test_missing_messages_rejected():
    response = client.post("/v1/chat/completions", json={"model": "mock-1"})
    assert response.status_code == 422