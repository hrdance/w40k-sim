import pytest

from w40k.engine.abilities import Ability, Situation, attack_outcomes, build_profile, keyword_matches, roll_odds
from w40k.engine.allocation import AllocModel, AttackGroup, allocate

INFANTRY = frozenset({"infantry", "imperium"})
VEHICLE = frozenset({"vehicle", "walker"})


def situation(**kw) -> Situation:
    return Situation(**{"defender_size": 5, "defender_keywords": INFANTRY, **kw})


def profile(*abilities: Ability, weapon_type="ranged", attacks="1", skill=3, strength=4, damage="1", **kw):
    return build_profile(weapon_type=weapon_type, attacks=attacks, skill=skill, strength=strength,
                         damage=damage, abilities=list(abilities), situation=situation(**kw))


def mean(dist):
    return sum(v * p for v, p in dist.items())


def expected(outcomes):
    """(expected wounds needing a save, expected mortal wounds) from one attack."""
    return (sum(w * p for (w, _), p in outcomes.items()), sum(m * p for (_, m), p in outcomes.items()))


# Against T4 with S4: wounds on 4+.
P_WOUND = 1 / 2


def test_keyword_matches():
    assert keyword_matches("infantry", INFANTRY)
    assert keyword_matches("monster/vehicle", VEHICLE)
    assert not keyword_matches("monster/vehicle", INFANTRY)
    assert keyword_matches("non-monster/vehicle", INFANTRY)
    assert not keyword_matches("non-MONSTER/VEHICLE", VEHICLE)


def test_plain_attack():
    saves, mortals = expected(attack_outcomes(profile(), 4, 1.0))
    assert saves == pytest.approx(4 / 6 * P_WOUND)
    assert mortals == 0


def test_sustained_hits_add_hits_on_a_critical():
    p = profile(Ability("sustained hits", "1", raw="Sustained Hits 1"))
    saves, _ = expected(attack_outcomes(p, 4, 1.0))
    assert saves == pytest.approx((4 / 6 + 1 / 6 * 1) * P_WOUND)
    assert p.applied == ["Sustained Hits 1"]
    d3 = profile(Ability("sustained hits", "D3"))
    assert expected(attack_outcomes(d3, 4, 1.0))[0] == pytest.approx((4 / 6 + 1 / 6 * 2) * P_WOUND)


def test_lethal_hits_wound_automatically_on_a_critical():
    saves, _ = expected(attack_outcomes(profile(Ability("lethal hits")), 4, 1.0))
    assert saves == pytest.approx(3 / 6 * P_WOUND + 1 / 6)


def test_torrent_hits_are_never_critical():
    p = profile(Ability("sustained hits", "2"), Ability("lethal hits"), skill=None)
    saves, _ = expected(attack_outcomes(p, 4, 1.0))
    assert saves == pytest.approx(P_WOUND)
    assert p.applied == []


def test_devastating_wounds_turn_critical_wounds_into_mortal_wounds():
    saves, mortals = expected(attack_outcomes(profile(Ability("devastating wounds")), 4, 1.0))
    assert mortals == pytest.approx(4 / 6 * 1 / 6)
    assert saves == pytest.approx(4 / 6 * (P_WOUND - 1 / 6))


def test_anti_lowers_the_critical_wound_roll_against_its_keyword():
    anti = Ability("anti", "4+", target="infantry", raw="Anti-Infantry 4+")
    # S3 v T4 wounds on 5+; a 4+ is now a critical wound, which always wounds.
    assert roll_odds(profile(anti, strength=3), 4).p_wound == pytest.approx(1 / 2)
    assert roll_odds(profile(anti, strength=3, defender_keywords=VEHICLE), 4).p_wound == pytest.approx(1 / 3)
    _, mortals = expected(attack_outcomes(profile(anti, Ability("devastating wounds")), 4, 1.0))
    assert mortals == pytest.approx(4 / 6 * 3 / 6)


def test_lethal_hits_not_taken_when_rolling_does_better():
    # Anti 2+ with Devastating Wounds: rolling gives a 5/6 chance of a mortal
    # wound, better than an automatic wound against a 2+ save.
    p = profile(Ability("lethal hits"), Ability("devastating wounds"), Ability("anti", "2+", target="infantry"))
    saves, mortals = expected(attack_outcomes(p, 4, p_fail_save=1 / 6))
    assert mortals == pytest.approx(4 / 6 * 5 / 6)
    assert saves == pytest.approx(0)  # every wound is critical on 2+


def test_twin_linked_rerolls_failed_wounds():
    assert roll_odds(profile(Ability("twin-linked")), 4).p_wound == pytest.approx(3 / 4)


def test_rapid_fire_and_melta_need_half_range():
    rf = Ability("rapid fire", "D3")
    assert mean(profile(rf).attacks) == 1
    assert mean(profile(rf, half_range=True).attacks) == pytest.approx(3)
    assert mean(profile(rf, half_range=True, weapon_type="melee").attacks) == 1
    melta = Ability("melta", "2")
    assert mean(profile(melta, damage="D6").damage) == pytest.approx(3.5)
    assert mean(profile(melta, damage="D6", half_range=True).damage) == pytest.approx(5.5)


def test_blast_and_cleave_add_attacks_per_five_models():
    assert mean(profile(Ability("blast"), attacks="3", defender_size=4).attacks) == 3
    assert mean(profile(Ability("blast", "2"), attacks="3", defender_size=12).attacks) == 7
    assert mean(profile(Ability("cleave", "1"), attacks="3", weapon_type="melee", defender_size=16).attacks) == 6


def test_heavy_needs_to_stay_still_and_lance_needs_a_charge():
    heavy = Ability("heavy")
    assert roll_odds(profile(heavy, skill=4), 4).hit_on == 4
    assert roll_odds(profile(heavy, skill=4, stationary=True), 4).hit_on == 3
    lance = Ability("lance")
    assert roll_odds(profile(lance), 4).wound_on == 4
    assert roll_odds(profile(lance, charged=True), 4).wound_on == 3


def test_keyword_scoped_ability_only_against_matching_targets():
    lethal = Ability("lethal hits", condition="non-monster/vehicle", raw="LETHAL HITS: non-MONSTER/VEHICLE")
    assert profile(lethal).lethal
    assert not profile(lethal, defender_keywords=VEHICLE).lethal


def test_duplicate_abilities_do_not_stack():
    p = profile(Ability("sustained hits", "1", raw="Sustained Hits 1"), Ability("sustained hits", "2"))
    assert mean(p.sustained) == 1
    assert p.applied == ["Sustained Hits 1"]


def test_psychic_and_ignores_cover_are_not_affected_by_cover():
    assert profile(in_cover=True).skill == 4
    psychic = profile(Ability("psychic"), in_cover=True)
    assert (psychic.skill, psychic.in_cover, psychic.applied) == (3, False, ["Psychic"])
    assert profile(Ability("ignores cover"), in_cover=True).skill == 3


def test_not_modelled_abilities_are_reported():
    p = profile(Ability("precision", raw="Precision"), Ability("hazardous", raw="Hazardous"), Ability("assault"))
    assert p.not_modelled == ["Precision", "Hazardous"]


def test_mortal_wounds_skip_saves_and_come_after_normal_damage():
    unit = [AllocModel("A", 3), AllocModel("B", 3)]
    # One normal wound that's always saved, then one mortal wound of 2.
    only_mortal = allocate(unit, [AttackGroup({(1, 1): 1.0}, [0.0, 0.0], {2: 1.0})])
    assert only_mortal.groups[0].expected_wounds_lost == 2
    # A normal 2 then a mortal 2 on the same model: the second destroys it,
    # and the extra 1 is lost rather than going to the next model.
    both = allocate(unit, [AttackGroup({(1, 1): 1.0}, [1.0, 1.0], {2: 1.0})])
    assert (both.expected_destroyed, both.groups[0].expected_wounds_lost) == (1, 3)
