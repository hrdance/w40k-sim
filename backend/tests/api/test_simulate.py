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


def simulate(client, defender, weapons, **extra):
    return client.post("/api/simulate", json={
        "attacker_id": SQUAD, "defender_id": defender, "weapons": weapons, **extra})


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
    assert body["target_model"] == "Heavy Walker"
    assert body["total_expected_damage"] == pytest.approx(r["expected_damage"])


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


def test_default_target_is_rank_and_file(client, weapon_ids):
    wid = weapon_ids[("Pulse Rifle", "Saturation")]
    # Leader and Trooper both have 2 wounds; the tie goes to the later line.
    assert simulate(client, SQUAD, [{"weapon_id": wid}]).json()["target_model"] == "Trooper"


def test_choose_defender_model(client, weapon_ids):
    wid = weapon_ids[("Pulse Rifle", "Saturation")]
    body = simulate(client, SQUAD, [{"weapon_id": wid}], defender_model_line=1).json()
    assert body["target_model"] == "Squad Leader"


def test_weapon_from_another_unit_rejected(client):
    resp = simulate(client, SQUAD, [{"weapon_id": 999999}])
    assert resp.status_code == 422


def test_unknown_unit_404(client, weapon_ids):
    wid = weapon_ids[("Pulse Rifle", "Saturation")]
    assert simulate(client, "nope", [{"weapon_id": wid}]).status_code == 404


def test_needs_a_weapon(client):
    assert simulate(client, SQUAD, []).status_code == 422
