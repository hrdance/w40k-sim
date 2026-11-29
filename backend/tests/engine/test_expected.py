import pytest

from w40k.engine.expected import expected_damage, save_roll_needed, wound_roll_needed
from w40k.engine.models import Model, Weapon


def make_marine(**overrides) -> Model:
    stats = dict(
        name="Marine", movement=6, toughness=4, save=3, wounds=2,
        leadership=6, obj_control=2, base_size=32,
    )
    stats.update(overrides)
    return Model(**stats)


BOLTER = Weapon("Bolter", range=24, attacks=1, skill=3, strength=4, ap=0, damage=1)


def test_basic_expected_damage():
    # 2/3 to hit, 1/2 to wound, 1/3 chance the 3+ save fails
    assert expected_damage(BOLTER, make_marine()) == pytest.approx(1 / 9)


@pytest.mark.parametrize(
    ("strength", "toughness", "needed"),
    [(8, 4, 2), (5, 4, 3), (4, 4, 4), (3, 4, 5), (2, 4, 6), (4, 7, 5), (3, 6, 6)],
)
def test_wound_roll_needed(strength, toughness, needed):
    assert wound_roll_needed(strength, toughness) == needed


def test_ap_worsens_armour_save():
    assert save_roll_needed(make_marine(), ap=-2) == 5


def test_invulnerable_used_when_better():
    assert save_roll_needed(make_marine(inv_save=4), ap=-3) == 4


def test_torrent_always_hits():
    flamer = Weapon("Flamer", range=12, attacks=3, skill=None, strength=4, ap=0, damage=1)
    # 3 attacks × always hit × 1/2 wound × 1/3 failed save
    assert expected_damage(flamer, make_marine()) == pytest.approx(0.5)


def test_no_save_when_ap_too_high():
    assert save_roll_needed(make_marine(), ap=-4) is None
