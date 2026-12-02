import pytest

from tests.conftest import FIXTURE_CSV
from w40k.data.parse import (
    ParsedKeyword, _counts_for_size, _parse_composition_line, parse_export, parse_keyword, to_int,
)


@pytest.mark.parametrize(
    ("text", "expected"),
    [('6"', 6), ("3+", 3), ("4*", 4), ("-1", -1), ("-", None), ("Melee", None), ("", None)],
)
def test_to_int(text, expected):
    assert to_int(text) == expected


@pytest.mark.parametrize(
    ("token", "name", "value", "target", "condition"),
    [
        ("Rapid Fire 1", "rapid fire", "1", None, None),
        ("rapid fire d6", "rapid fire", "D6", None, None),
        ("Sustained Hits D3", "sustained hits", "D3", None, None),
        ("Torrent", "torrent", None, None, None),
        ("Twin-linked", "twin-linked", None, None, None),
        ("Anti-Infantry 4+", "anti", "4+", "infantry", None),
        ("anti-monster/vehicle 2+", "anti", "2+", "monster/vehicle", None),
        ("Lethal Hits: non-monster/vehicle", "lethal hits", None, None, "non-monster/vehicle"),
        ("Sustained Hits 1: monster/vehicle", "sustained hits", "1", None, "monster/vehicle"),
        ("Melta 2", "melta", "2", None, None),
    ],
)
def test_parse_keyword(token, name, value, target, condition):
    assert parse_keyword(token) == ParsedKeyword(name, value, target, condition, token)


@pytest.fixture(scope="module")
def export():
    return parse_export(FIXTURE_CSV)


@pytest.fixture(scope="module")
def units(export):
    return {u.name: u for u in export.units}


def test_stamp_and_factions(export):
    assert export.source_stamp == "2026-11-23 01:43:36"
    assert export.factions == [("TF", "Test Force"), ("OF", "Other Force")]


def test_unknown_faction_skipped(export, units):
    assert "Orphan Unit" not in units
    assert any("Orphan Unit" in w for w in export.warnings)


def test_models(units):
    leader, trooper = units["Line Squad"].models
    assert (leader.name, leader.movement, leader.toughness, leader.save) == ("Squad Leader", 6, 4, 3)
    assert (leader.wounds, leader.leadership, leader.obj_control) == (2, 6, 2)
    assert leader.inv_save is None


def test_invulnerable_note_and_broken_model(export, units):
    [walker] = units["Heavy Walker"].models  # the row with no stats is skipped
    assert walker.inv_save == 5
    assert walker.inv_save_note == "Against ranged attacks only"
    assert any("Broken Row" in w for w in export.warnings)


def test_multi_profile_weapon_split(units):
    focused, saturation = units["Line Squad"].weapons[:2]
    assert (focused.name, focused.profile, focused.group_line) == ("Pulse Rifle", "Focused", 1)
    assert (saturation.name, saturation.profile, saturation.group_line) == ("Pulse Rifle", "Saturation", 1)
    assert (saturation.attacks, saturation.strength, saturation.ap, saturation.damage) == ("2", 5, -1, "1")


def test_single_profile_name_with_dash_kept(units):
    blade = units["Line Squad"].weapons[3]
    assert (blade.name, blade.profile, blade.type, blade.range) == ("Power Blade - Edge", None, "melee", None)
    assert [(k.name, k.target, k.value, k.condition) for k in blade.keywords] == [
        ("anti", "infantry", "4+", None),
        ("lethal hits", None, None, "non-monster/vehicle"),
    ]


def test_torrent_weapon(units):
    flamer = units["Line Squad"].weapons[2]
    assert flamer.skill is None
    assert flamer.attacks == "D6"
    assert [k.name for k in flamer.keywords] == ["pistol", "torrent"]  # HTML stripped


def test_non_weapon_wargear_skipped_silently(export, units):
    assert len(units["Line Squad"].weapons) == 4
    assert not any("Combat Shield" in w for w in export.warnings)


def test_dice_values_and_bad_weapon(export, units):
    weapons = units["Heavy Walker"].weapons
    assert "Weird Gun" not in [w.name for w in weapons]  # it has A="lots"
    cannon = weapons[0]
    assert (cannon.attacks, cannon.damage) == ("D6+3", "D3+3")
    assert any("Weird Gun" in w for w in export.warnings)


def test_keywords_deduplicated(units):
    assert units["Line Squad"].keywords == [
        ("Infantry", False), ("Battleline", False), ("Test Force", True)]


def test_costs_deduplicated(units):
    assert units["Line Squad"].costs == [(5, 90), (10, 180)]
    assert units["Heavy Walker"].costs == [(1, 200)]


def _loadout(unit):
    return [(d.model_line, d.group_line, d.count, d.raw_name) for d in unit.default_wargear]


def test_loadout_text_keeps_sections_on_lines(units):
    assert units["Line Squad"].loadout.split("\n") == [
        "The Squad Leader is equipped with: flame pistol; Power Blade - Edge; combat shield.",
        "Every Trooper model is equipped with: 1 Pulse Rifle; 1 plasma whip.",
        "1 Heavy Gunner is equipped with: siege cannon.",
        "Designer’s Note: Not a loadout.",
    ]


def test_loadout_per_model(units):
    # Leader: case-insensitive matches; the shield isn't a weapon so isn't listed.
    # Trooper: "plasma whip" isn't on the datasheet, so kept unmatched.
    # "Heavy Gunner" isn't a model in this unit, so that section is dropped.
    assert _loadout(units["Line Squad"]) == [
        (1, 3, 1, "flame pistol"),
        (1, 4, 1, "Power Blade - Edge"),
        (2, 1, 1, "Pulse Rifle"),  # multi-profile weapon: matched by its group
        (2, None, 1, "plasma whip"),
    ]


def test_unnumbered_wargear_grouped_by_name(units):
    # Heavy Walker's rows have no line numbers (as some real datasheets do),
    # use an en dash, and the lance's two profiles aren't adjacent.
    assert [(w.name, w.profile, w.group_line) for w in units["Heavy Walker"].weapons] == [
        ("Siege Cannon", None, 1),
        ("Melta Lance", "focused", 2),
        ("Melta Lance", "dispersed", 2),
    ]


def test_loadout_single_model_plural_and_commas(units):
    # No <b> tags; "2 siege cannons" is plural; the last item uses a comma
    # instead of ";". "weird gun" was skipped as a broken profile (already
    # warned about), so it isn't listed again.
    assert _loadout(units["Heavy Walker"]) == [(None, 1, 2, "siege cannons"), (None, 2, 1, "melta lance")]


def test_loadout_warnings(export):
    assert any("plasma whip" in w for w in export.warnings)
    assert any("Heavy Gunner" in w for w in export.warnings)
    assert not any("combat shield" in w.lower() for w in export.warnings)
    assert not any("weird gun" in w for w in export.warnings)


def test_core_abilities(export, units):
    # Datasheet abilities (free text) are skipped; a core ability on one
    # model keeps that model's name.
    assert [(a.name, a.parameter, a.model) for a in units["Line Squad"].abilities] == [
        ("Deep Strike", None, None), ("Stealth", None, "Squad Leader")]
    assert [(a.name, a.parameter) for a in units["Heavy Walker"].abilities] == [("Feel No Pain", "6+")]
    assert [a.name for a in units["Ghost Team"].abilities] == ["Stealth"]
    assert any("Ghost Team" in w and "000000999" in w for w in export.warnings)


def test_composition_per_size(units):
    # "1 Squad Leader model" + "4-9 Trooper models": a leader can't double, so
    # the extra 5 models at size 10 are all Troopers.
    assert units["Line Squad"].composition == [(5, 1, 1), (5, 2, 4), (10, 1, 1), (10, 2, 9)]
    # One profile, and the " - EPIC HERO" suffix is ignored.
    assert units["Heavy Walker"].composition == [(1, 1, 1)]


@pytest.mark.parametrize(
    ("text", "parts"),
    [
        ("4-9 Intercessor models", [("Intercessor models", 4, 9)]),
        ("1 Shock Trooper Sergeant and 9 Shock Troopers",
         [("Shock Trooper Sergeant", 1, 1), ("Shock Troopers", 9, 9)]),
        ("1 Grenadier Sergeant, 7 Grenadiers and 1 Heavy Weapons Team",
         [("Grenadier Sergeant", 1, 1), ("Grenadiers", 7, 7), ("Heavy Weapons Team", 1, 1)]),
        ("1 Rein and Raus", [("Rein and Raus", 1, 1)]),
        ("OR", None),
    ],
)
def test_parse_composition_line(text, parts):
    assert _parse_composition_line(text) == parts


def test_counts_for_size_scales_or_fills_rank_and_file():
    boyz = [(1, 1, 2), (2, 9, 18)]  # 1-2 Nobs, 9-18 Boys
    assert _counts_for_size(boyz, 10) == {1: 1, 2: 9}
    assert _counts_for_size(boyz, 20) == {1: 2, 2: 18}
    assert _counts_for_size(boyz, 15) == {1: 1, 2: 14}
    assert _counts_for_size(boyz, 40) is None
