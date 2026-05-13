import pytest
import os
os.environ["FIRESTORE_EMULATOR_HOST"] = "localhost:8081"
os.environ["FIRESTORE_PROJECT_ID"] = "covercheck-dev"
os.environ.setdefault("LIVEKIT_URL", "ws://localhost:7880")
os.environ.setdefault("LIVEKIT_API_KEY", "devkey")
os.environ.setdefault("LIVEKIT_API_SECRET", "secret")

from fastapi.testclient import TestClient
from api.main import app

client = TestClient(app)

def test_health():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}

def test_list_payers():
    response = client.get("/payers")
    assert response.status_code == 200
    payers = response.json()
    assert any(p["id"] == "aetna" for p in payers)
    assert any(p["id"] == "uhc" for p in payers)
    assert len(payers) == 5

def test_create_check_returns_call_id():
    response = client.post("/checks", json={
        "procedure": "MRI Scan",
        "payer": "aetna",
        "member_id": "TEST123",
    })
    assert response.status_code == 200
    data = response.json()
    assert "call_id" in data
    assert "room_token" in data
    assert "room_name" in data

def test_get_check_status():
    create_resp = client.post("/checks", json={
        "procedure": "MRI Scan",
        "payer": "aetna",
        "member_id": "TEST123",
    })
    call_id = create_resp.json()["call_id"]
    status_resp = client.get(f"/checks/{call_id}")
    assert status_resp.status_code == 200
    data = status_resp.json()
    assert data["call_id"] == call_id
    assert data["status"] == "pending"

def test_get_check_not_found():
    response = client.get("/checks/nonexistent-id")
    assert response.status_code == 404
