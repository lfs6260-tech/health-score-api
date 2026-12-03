import os
import tempfile

import pytest
from fastapi.testclient import TestClient


@pytest.fixture()
def client(monkeypatch):
    # Use a fresh database file for every test.
    path = os.path.join(tempfile.mkdtemp(), "test.db")
    from app import db
    monkeypatch.setattr(db, "DB_PATH", path)
    from app.main import app
    with TestClient(app) as c:
        yield c


NEW = dict(name="Test Clinic", activation=50, trend=0, logins=3, tickets=1, critical=0, nps=10, renewal=100, sponsor=True, onboarded=True)


def test_seeds_sample_accounts(client):
    accounts = client.get("/accounts").json()
    assert len(accounts) == 6
    scores = [a["health"]["score"] for a in accounts]
    assert scores == sorted(scores)  # most at risk first
    assert accounts[0]["name"] == "Summit Employer Benefits"


def test_create_read_update_delete(client):
    created = client.post("/accounts", json=NEW)
    assert created.status_code == 201
    account_id = created.json()["id"]

    assert client.get(f"/accounts/{account_id}").json()["name"] == "Test Clinic"

    updated = client.put(f"/accounts/{account_id}", json={**NEW, "activation": 95}).json()
    assert updated["activation"] == 95
    assert updated["health"]["score"] > created.json()["health"]["score"]

    assert client.delete(f"/accounts/{account_id}").status_code == 204
    assert client.get(f"/accounts/{account_id}").status_code == 404


def test_rejects_bad_input(client):
    assert client.post("/accounts", json={**NEW, "activation": 150}).status_code == 422
    assert client.post("/accounts", json={**NEW, "tickets": 1, "critical": 2}).status_code == 422


def test_score_without_saving(client):
    before = len(client.get("/accounts").json())
    result = client.post("/score", json=NEW).json()
    assert result["tier"] in ("Healthy", "Watch", "At risk")
    assert len(client.get("/accounts").json()) == before


def test_filters_and_summary(client):
    at_risk = client.get("/accounts", params={"tier": "At risk"}).json()
    assert {a["name"] for a in at_risk} == {"Summit Employer Benefits", "Northgate Senior Living"}
    summary = client.get("/accounts/summary").json()
    assert summary["by_status"] == {"Healthy": 2, "Watch": 2, "At risk": 2}
    assert [u["name"] for u in summary["urgent_renewals"]] == ["Summit Employer Benefits", "Northgate Senior Living"]


def test_csv_round_trip(client):
    csv_text = client.get("/accounts/export.csv").text
    assert csv_text.splitlines()[0].startswith("name,activation")
    result = client.post("/accounts/import?replace=true", content=csv_text, headers={"Content-Type": "text/csv"}).json()
    assert result == {"imported": 6, "skipped": []}
    assert len(client.get("/accounts").json()) == 6


def test_import_reports_bad_rows(client):
    csv_text = "name,activation,trend,logins,tickets,critical,nps,renewal,sponsor,onboarded\nGood,50,0,3,0,0,10,100,yes,yes\nBad,500,0,3,0,0,10,100,yes,yes\n"
    result = client.post("/accounts/import", content=csv_text, headers={"Content-Type": "text/csv"}).json()
    assert result["imported"] == 1
    assert len(result["skipped"]) == 1 and result["skipped"][0].startswith("Bad")


def test_import_missing_columns(client):
    r = client.post("/accounts/import", content="name,activation\nX,5\n", headers={"Content-Type": "text/csv"})
    assert r.status_code == 400
    assert "Missing column" in r.json()["detail"]
