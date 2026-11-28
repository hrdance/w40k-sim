import pytest
from fastapi.testclient import TestClient

from w40k.api.main import app

client = TestClient(app)


def test_presets():
    body = client.get("/api/presets").json()
    assert body["weapons"][0]["name"] == "Bolt rifle"
    assert body["models"][0]["name"] == "Intercessor"


def test_bolt_rifle_vs_intercessor():
    presets = client.get("/api/presets").json()
    resp = client.post("/api/expected-damage", json={
        "weapon": presets["weapons"][0],
        "target": presets["models"][0],
    })
    assert resp.status_code == 200
    body = resp.json()
    # 2 attacks × 2/3 hit × 1/2 wound × 1/2 failed save (3+ worsened to 4+)
    assert body["expected_damage"] == pytest.approx(1 / 3)
    assert body["save_on"] == 4


def test_invalid_skill_rejected():
    presets = client.get("/api/presets").json()
    weapon = {**presets["weapons"][0], "skill": 7}
    resp = client.post("/api/expected-damage", json={
        "weapon": weapon,
        "target": presets["models"][0],
    })
    assert resp.status_code == 422
