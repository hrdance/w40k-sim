import pytest

from tests.conftest import FIXTURE_CSV
from w40k.data.parse import ParsedKeyword, parse_export, parse_keyword, to_int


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
    [cannon] = units["Heavy Walker"].weapons  # "Weird Gun" has A="lots"
    assert (cannon.attacks, cannon.damage) == ("D6+3", "D3+3")
    assert any("Weird Gun" in w for w in export.warnings)


def test_keywords_deduplicated(units):
    assert units["Line Squad"].keywords == [
        ("Infantry", False), ("Battleline", False), ("Test Force", True)]


def test_costs_deduplicated(units):
    assert units["Line Squad"].costs == [(5, 90), (10, 180)]
    assert units["Heavy Walker"].costs == [(1, 200)]
