from math import comb

import pytest
from fastapi.testclient import TestClient

from tests.conftest import no_fetch
from w40k.api.main import create_app
from w40k.data.refresh import refresh

SQUAD, WALKER = "000000001", "000000002"


@pytest.fixture
def client(settings):
    app = create_app(settings)
    with TestClient(app) as c:
        refresh(settings, app.state.db, fetch=no_fetch)
        yield c


@pytest.fixture
def weapon_ids(client):
    unit = client.get(f"/api/units/{SQUAD}").json()
    return {(w["name"], w["profile"]): w["id"] for w in unit["weapons"]}


def simulate(client, defender, weapons, attacker=SQUAD, **extra):
    return client.post("/api/simulate", json={
        "attacker_id": attacker, "defender_id": defender, "weapons": weapons, **extra})


def test_saturation_vs_walker(client, weapon_ids):
    wid = weapon_ids[("Pulse Rifle", "Saturation")]
    resp = simulate(client, WALKER, [{"weapon_id": wid, "count": 2}])
    assert resp.status_code == 200
    body = resp.json()
    [r] = body["results"]
    # S5 vs T10 wounds on 6+; AP-1 makes the 2+ save a 3+, better than the 5+ invuln.
    assert (r["hit_on"], r["wound_on"], r["save_on"]) == (3, 6, 3)
    # 2 attacks × 2/3 × 1/6 × 1/3 × 1 damage, for 2 models
    assert r["expected_damage"] == pytest.approx(2 * (2 * 2 / 3 * 1 / 6 * 1 / 3))
    assert body["total_expected_damage"] == pytest.approx(r["expected_damage"])
    # 1 damage at a time into a 12-wound model with at most 4 attacks: nothing
    # is wasted, so wounds lost matches raw damage.
    assert body["expected_wounds_lost"] == pytest.approx(r["expected_damage"])
    assert body["defender_models"] == [{"name": "Heavy Walker", "count": 1, "wounds": 12}]


def test_torrent_and_dice_average(client, weapon_ids):
    wid = weapon_ids[("Flame Pistol", None)]
    body = simulate(client, SQUAD, [{"weapon_id": wid}]).json()
    [r] = body["results"]
    # D6 attacks average 3.5; Torrent always hits; S4 vs T4 on 4+; 3+ save fails 1/3.
    assert (r["attacks"], r["attacks_avg"], r["hit_on"], r["p_hit"]) == ("D6", 3.5, None, 1.0)
    assert r["expected_damage"] == pytest.approx(3.5 * 1 / 2 * 1 / 3)


def test_total_sums_weapons(client, weapon_ids):
    picks = [{"weapon_id": weapon_ids[("Pulse Rifle", "Focused")]},
             {"weapon_id": weapon_ids[("Power Blade - Edge", None)]}]
    body = simulate(client, SQUAD, picks).json()
    assert body["total_expected_damage"] == pytest.approx(
        sum(r["expected_damage"] for r in body["results"]))


def test_defender_makeup_and_size(client, weapon_ids):
    wid = weapon_ids[("Pulse Rifle", "Saturation")]
    body = simulate(client, SQUAD, [{"weapon_id": wid}]).json()
    # From the unit composition; rank and file take attacks first.
    assert body["defender_models"] == [
        {"name": "Trooper", "count": 4, "wounds": 2}, {"name": "Squad Leader", "count": 1, "wounds": 2}]
    assert (body["defender_size"], body["defender_wounds"]) == (5, 10)
    body = simulate(client, SQUAD, [{"weapon_id": wid}], defender_size=10).json()
    assert body["defender_models"][0]["count"] == 9
    assert simulate(client, SQUAD, [{"weapon_id": wid}], defender_size=7).status_code == 422


def test_overkill_not_carried_over(client):
    walker = client.get(f"/api/units/{WALKER}").json()
    cannon = next(w["id"] for w in walker["weapons"] if w["name"] == "Siege Cannon")
    body = simulate(client, SQUAD, [{"weapon_id": cannon}], attacker=WALKER).json()
    # D6+3 attacks; each gets through on 4+ to hit, 2+ to wound (S12 v T4) and
    # a failed 6+ save (AP-3 on 3+): p = 1/2 x 5/6 x 5/6. Each one deals
    # D3+3 damage to a 2-wound model, so kills exactly one, capped at 5.
    p = 1 / 2 * 5 / 6 * 5 / 6
    expected = sum(
        1 / 6 * sum(comb(a, k) * p**k * (1 - p) ** (a - k) * min(k, 5) for k in range(a + 1))
        for a in range(4, 10))
    assert body["expected_destroyed"] == pytest.approx(expected)
    assert body["expected_wounds_lost"] == pytest.approx(2 * expected)
    assert body["total_expected_damage"] > 2 * body["expected_wounds_lost"]  # lots of overkill
    assert sum(body["destroyed_distribution"]) == pytest.approx(1)
    assert body["p_wiped"] == pytest.approx(body["destroyed_distribution"][5])


def test_weapon_from_another_unit_rejected(client):
    resp = simulate(client, SQUAD, [{"weapon_id": 999999}])
    assert resp.status_code == 422


def test_unknown_unit_404(client, weapon_ids):
    wid = weapon_ids[("Pulse Rifle", "Saturation")]
    assert simulate(client, "nope", [{"weapon_id": wid}]).status_code == 404


def test_needs_a_weapon(client):
    assert simulate(client, SQUAD, []).status_code == 422
