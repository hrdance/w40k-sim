import pytest

from w40k.engine.modifiers import cover_applies, skill_against, worsen_skill


@pytest.mark.parametrize(("skill", "by", "expected"), [
    (3, 1, 4),
    (5, 1, 6),
    (6, 1, 6),      # BS can't be worsened to 7+
    (2, -1, 2),     # or improved to 1+
    (None, 1, None),  # Torrent still hits automatically
])
def test_worsen_skill(skill, by, expected):
    assert worsen_skill(skill, by) == expected


def test_cover_only_against_ranged():
    assert cover_applies("ranged", set())
    assert not cover_applies("melee", set())


def test_ignores_cover():
    assert not cover_applies("ranged", {"ignores cover", "assault"})


def test_skill_against():
    assert skill_against(3, "ranged", set(), in_cover=True) == 4
    assert skill_against(3, "ranged", set(), in_cover=False) == 3
    assert skill_against(3, "melee", set(), in_cover=True) == 3
    assert skill_against(3, "ranged", {"ignores cover"}, in_cover=True) == 3
