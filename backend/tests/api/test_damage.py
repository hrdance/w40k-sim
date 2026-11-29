import pytest
from fastapi.testclient import TestClient

from w40k.api.main import app

client = TestClient(app)

BOLT_RIFLE = {"name": "Bolt rifle", "range": 24, "attacks": 2, "skill": 3,
              "strength": 4, "ap": -1, "damage": 1}
MARINE = {"name": "Marine", "movement": 6, "toughness": 4, "save": 3, "wounds": 2,
          "leadership": 6, "obj_control": 2, "base_size": 32}


def test_expected_damage_from_stats():
    resp = client.post("/api/expected-damage", json={"weapon": BOLT_RIFLE, "target": MARINE})
    assert resp.status_code == 200
    body = resp.json()
    # 2 attacks × 2/3 hit × 1/2 wound × 1/2 failed save (3+ worsened to 4+)
    assert body["expected_damage"] == pytest.approx(1 / 3)
    assert body["save_on"] == 4


def test_invalid_skill_rejected():
    weapon = {**BOLT_RIFLE, "skill": 7}
    resp = client.post("/api/expected-damage", json={"weapon": weapon, "target": MARINE})
    assert resp.status_code == 422
