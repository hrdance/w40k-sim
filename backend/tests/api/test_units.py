import pytest
from fastapi.testclient import TestClient

from tests.conftest import no_fetch
from w40k.api.main import create_app
from w40k.data.refresh import refresh


@pytest.fixture
def client(settings):
    app = create_app(settings)
    with TestClient(app) as c:  # "with" runs the lifespan (startup/shutdown)
        refresh(settings, app.state.db, fetch=no_fetch)
        yield c


def test_unavailable_until_loaded(settings):
    with TestClient(create_app(settings)) as c:
        assert c.get("/api/units").status_code == 503
        assert c.get("/api/health").json() == {"status": "loading", "data": None}


def test_health_reports_import(client):
    body = client.get("/api/health").json()
    assert body["status"] == "ok"
    assert body["data"]["source_stamp"] == "2026-11-23 01:43:36"
    assert body["data"]["unit_count"] == 3


def test_factions(client):
    assert client.get("/api/factions").json() == [
        {"id": "OF", "name": "Other Force"}, {"id": "TF", "name": "Test Force"}]


def test_list_and_search_units(client):
    names = [u["name"] for u in client.get("/api/units", params={"faction_id": "TF"}).json()]
    assert names == ["Heavy Walker", "Line Squad"]
    found = client.get("/api/units", params={"q": "squad"}).json()
    assert [u["id"] for u in found] == ["000000001"]


def test_unit_detail(client):
    unit = client.get("/api/units/000000001").json()
    assert unit["name"] == "Line Squad"
    assert [m["name"] for m in unit["models"]] == ["Squad Leader", "Trooper"]
    rifle = unit["weapons"][1]
    assert (rifle["name"], rifle["profile"], rifle["attacks"]) == ("Pulse Rifle", "Saturation", "2")
    assert [k["name"] for k in rifle["keywords"]] == ["assault", "rapid fire"]
    assert unit["costs"] == [{"models": 5, "points": 90}, {"models": 10, "points": 180}]
    assert unit["loadout"].startswith("The Squad Leader is equipped with:")
    assert unit["composition"][:2] == [
        {"size": 5, "model_line": 1, "count": 1}, {"size": 5, "model_line": 2, "count": 4}]
    assert unit["default_wargear"][2] == {
        "model_line": 2, "group_line": 1, "count": 1, "raw_name": "Pulse Rifle"}
    assert unit["abilities"] == [
        {"name": "Deep Strike", "parameter": None, "model": None},
        {"name": "Stealth", "parameter": None, "model": "Squad Leader"}]


def test_unknown_unit_404(client):
    assert client.get("/api/units/nope").status_code == 404
