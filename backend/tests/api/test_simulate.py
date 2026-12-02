from math import comb

import pytest
from fastapi.testclient import TestClient

from tests.conftest import no_fetch
from w40k.api.main import create_app
from w40k.data.refresh import refresh

SQUAD, WALKER, GHOSTS = "000000001", "000000002", "000000004"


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
    # D6+3 attacks, +1 for Blast against 5 models. Each hits on 4+; a 6 is a
    # critical hit, which Sustained Hits D3 turns into 1+D3 hits. Each hit
    # gets through on 2+ to wound (S12 v T4) and a failed 6+ save (AP-3 on
    # 3+): q = 5/6 x 5/6. Each deals D3+3 damage to a 2-wound model, so
    # kills exactly one, capped at 5.
    q = 5 / 6 * 5 / 6
    hits = {0: 1 / 2, 1: 1 / 3, 2: 1 / 18, 3: 1 / 18, 4: 1 / 18}
    per_attack = [0.0] * 5   # [k] = chance one attack gets k hits through
    for h, ph in hits.items():
        for k in range(h + 1):
            per_attack[k] += ph * comb(h, k) * q**k * (1 - q) ** (h - k)

    def through(attacks):
        dist = [1.0]
        for _ in range(attacks):
            new = [0.0] * (len(dist) + 4)
            for i, pi in enumerate(dist):
                for k, pk in enumerate(per_attack):
                    new[i + k] += pi * pk
            dist = new
        return dist

    expected = sum(1 / 6 * sum(min(k, 5) * pk for k, pk in enumerate(through(a))) for a in range(5, 11))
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


def test_cover_worsens_ranged_bs(client, weapon_ids):
    wid = weapon_ids[("Pulse Rifle", "Saturation")]
    [r] = simulate(client, SQUAD, [{"weapon_id": wid}], in_cover=True).json()["results"]
    # BS 3+ becomes 4+, so only the chance to hit changes.
    assert (r["hit_on"], r["p_hit"], r["in_cover"]) == (4, pytest.approx(1 / 2), True)
    [plain] = simulate(client, SQUAD, [{"weapon_id": wid}]).json()["results"]
    assert plain["in_cover"] is False
    assert r["expected_damage"] == pytest.approx(plain["expected_damage"] * (1 / 2) / (2 / 3))


def test_cover_ignored_by_melee_torrent_and_ignores_cover(client, weapon_ids):
    blade = weapon_ids[("Power Blade - Edge", None)]
    flamer = weapon_ids[("Flame Pistol", None)]
    body = simulate(client, SQUAD, [{"weapon_id": blade}, {"weapon_id": flamer}], in_cover=True).json()
    blade_r, flamer_r = body["results"]
    assert (blade_r["hit_on"], blade_r["in_cover"]) == (3, False)
    assert (flamer_r["hit_on"], flamer_r["p_hit"]) == (None, 1.0)

    walker = client.get(f"/api/units/{WALKER}").json()
    lance = next(w["id"] for w in walker["weapons"] if w["profile"] == "dispersed")
    [r] = simulate(client, SQUAD, [{"weapon_id": lance}], attacker=WALKER, in_cover=True).json()["results"]
    assert (r["hit_on"], r["in_cover"]) == (3, False)


def test_stealth_always_has_cover_from_shooting(client, weapon_ids):
    rifle = weapon_ids[("Pulse Rifle", "Saturation")]
    blade = weapon_ids[("Power Blade - Edge", None)]
    body = simulate(client, GHOSTS, [{"weapon_id": rifle}, {"weapon_id": blade}]).json()
    rifle_r, blade_r = body["results"]
    assert (rifle_r["hit_on"], rifle_r["in_cover"]) == (4, True)   # without in_cover being sent
    assert (blade_r["hit_on"], blade_r["in_cover"]) == (3, False)  # melee is unaffected
    # Sending in_cover too changes nothing: cover doesn't stack.
    again = simulate(client, GHOSTS, [{"weapon_id": rifle}], in_cover=True).json()
    assert again["results"][0]["hit_on"] == 4


def test_stealth_on_only_some_models_gives_no_cover(client, weapon_ids):
    # Line Squad's leader has Stealth but the troopers don't.
    rifle = weapon_ids[("Pulse Rifle", "Saturation")]
    [r] = simulate(client, SQUAD, [{"weapon_id": rifle}]).json()["results"]
    assert (r["hit_on"], r["in_cover"]) == (3, False)


def test_half_range_and_stationary_toggles(client, weapon_ids):
    # Pulse Rifle (Focused): A1, Rapid Fire 1, Heavy.
    wid = weapon_ids[("Pulse Rifle", "Focused")]
    [plain] = simulate(client, SQUAD, [{"weapon_id": wid}]).json()["results"]
    assert (plain["attacks_avg"], plain["hit_on"], plain["abilities"]) == (1, 3, [])
    [close] = simulate(client, SQUAD, [{"weapon_id": wid}], half_range=True, stationary=True).json()["results"]
    assert (close["attacks_avg"], close["hit_on"]) == (2, 2)
    assert close["abilities"] == ["Rapid Fire 1", "Heavy"]
    assert close["expected_hits"] == pytest.approx(2 * 5 / 6)


def test_anti_and_lethal_hits_in_melee(client, weapon_ids):
    # Power Blade (Edge): A4 WS3+ S5, Anti-Infantry 4+, Lethal Hits against
    # non-Monster/Vehicle. Against the infantry squad both apply.
    wid = weapon_ids[("Power Blade - Edge", None)]
    [r] = simulate(client, SQUAD, [{"weapon_id": wid}]).json()["results"]
    assert set(r["abilities"]) == {"Anti-infantry 4+", "Lethal Hits: non-monster/vehicle"}
    assert r["p_critical_wound"] == pytest.approx(1 / 2)
    assert r["expected_mortal_wounds"] == 0
    [w] = simulate(client, WALKER, [{"weapon_id": wid}]).json()["results"]
    assert w["abilities"] == []
