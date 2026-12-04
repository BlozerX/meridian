from fastapi.testclient import TestClient
import pytest
from apps.api import main, security, agents


@pytest.fixture
def client(factory, monkeypatch):
    for module in (main, security, agents):
        monkeypatch.setattr(module, "Session", factory)
    with TestClient(main.app) as client:
        yield client


def token(client, username="south"):
    response = client.post("/auth/login", json={"username": username, "password": "testing-password-only"})
    assert response.status_code == 200
    return {"Authorization": "Bearer " + response.json()["access_token"]}


def test_auth_and_admin_boundary(client):
    assert client.get("/overview").status_code == 401
    assert client.post("/auth/login", json={"username": "south", "password": "wrong"}).status_code == 401
    headers = token(client)
    assert client.get("/pipelines", headers=headers).status_code == 403
    rows = client.post(
        "/query", headers=headers, json={"sql": "SELECT DISTINCT region FROM fact_sales"}
    ).json()["rows"]
    assert rows == [{"region": "South India"}]


def test_document_ingestion_and_retrieval(client):
    headers = token(client, "admin")
    response = client.post(
        "/documents",
        headers=headers,
        files={"file": ("test.md", b"Unique approved procurement guideline", "text/markdown")},
        data={"department": "operations", "region": "North India"},
    )
    assert response.status_code == 200
    identifier = response.json()["id"]
    assert client.get("/documents/" + identifier, headers=token(client)).status_code == 404
    assert client.get("/documents/" + identifier, headers=headers).status_code == 200


def test_investigation_ownership_and_stream(client):
    headers = token(client)
    response = client.post(
        "/investigations", headers=headers, json={"question": "Why did South India revenue decline?"}
    )
    assert response.status_code == 202
    identifier = response.json()["id"]
    stream = client.get(f"/investigations/{identifier}/events", headers=headers)
    assert "event: done" in stream.text
    job = client.get(f"/investigations/{identifier}", headers=headers).json()
    assert job["status"] == "completed"
    assert job["state"]["report"]["status"] == "verified"
    assert client.get(f"/investigations/{identifier}", headers=token(client, "finance")).status_code == 404
