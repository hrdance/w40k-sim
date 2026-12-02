import pytest

from w40k.engine.allocation import AllocModel, AttackGroup, allocate, dice_distribution, repeat
from w40k.engine.dice import DiceExpr


def squad(n: int, wounds: int) -> list[AllocModel]:
    return [AllocModel(f"Model {i}", wounds) for i in range(n)]


def sure_hits(attacks: int, damage: int, models: int, p: float = 1.0) -> AttackGroup:
    """Attacks that always get through (or with chance p), fixed damage."""
    return AttackGroup.simple({attacks: 1.0}, [p] * models, {damage: 1.0})


def test_dice_distribution():
    assert dice_distribution(DiceExpr.parse("D3+1")) == pytest.approx({2: 1 / 3, 3: 1 / 3, 4: 1 / 3})
    assert dice_distribution(DiceExpr.parse("2")) == {2: 1.0}
    two_d6 = dice_distribution(DiceExpr.parse("2D6"))
    assert two_d6[7] == pytest.approx(6 / 36)
    assert sum(two_d6.values()) == pytest.approx(1)


def test_repeat_sums_models():
    assert repeat({1: 0.5, 2: 0.5}, 2) == pytest.approx({2: 0.25, 3: 0.5, 4: 0.25})


def test_overkill_is_lost():
    # Two unsaved 3-damage attacks on 2-wound models: 6 damage, but 2 kills.
    result = allocate(squad(5, 2), [sure_hits(2, 3, 5)])
    assert result.destroyed[2] == pytest.approx(1)
    assert result.groups[0].expected_wounds_lost == pytest.approx(4)


def test_damaged_model_takes_the_next_hit():
    # A 3-wound model takes 2, then 2 more: it dies and the spare 1 is lost.
    result = allocate(squad(2, 3), [sure_hits(2, 2, 2)])
    assert result.destroyed[1] == pytest.approx(1)
    assert result.groups[0].expected_wounds_lost == pytest.approx(3)


def test_cannot_kill_more_than_the_unit():
    result = allocate(squad(5, 2), [sure_hits(20, 3, 5)])
    assert result.p_wiped == pytest.approx(1)
    assert result.expected_destroyed == pytest.approx(5)


def test_one_damage_matches_the_average():
    # With 1 damage and wounds to spare, nothing is wasted, so wounds lost is
    # just attacks x P(gets through), as in the analytical engine.
    result = allocate([AllocModel("Big", 100)], [sure_hits(12, 1, 1, p=0.25)])
    assert result.groups[0].expected_wounds_lost == pytest.approx(12 * 0.25)


def test_saves_use_the_allocated_model():
    # The first model always fails its save, the second never does, so
    # however many attacks there are, exactly one model dies.
    result = allocate(squad(2, 1), [AttackGroup.simple({10: 1.0}, [1.0, 0.0], {1: 1.0})])
    assert result.destroyed == pytest.approx([0, 1, 0])


def test_random_attacks_and_damage():
    # 1 or 2 attacks, 1 or 2 damage each (50/50), always through, against one
    # 2-wound model: it survives only on 1 attack doing 1 damage.
    group = AttackGroup.simple({1: 0.5, 2: 0.5}, [1.0], {1: 0.5, 2: 0.5})
    result = allocate(squad(1, 2), [group])
    assert result.destroyed == pytest.approx([0.25, 0.75])


def test_groups_accumulate_in_order():
    result = allocate(squad(5, 1), [sure_hits(2, 1, 5), sure_hits(1, 1, 5)])
    assert [g.expected_destroyed for g in result.groups] == pytest.approx([2, 3])


def test_distribution_sums_to_one():
    group = AttackGroup.simple(dice_distribution(DiceExpr.parse("2D6")), [0.3] * 10,
                        dice_distribution(DiceExpr.parse("D3")))
    result = allocate(squad(10, 2), [group])
    assert sum(result.destroyed) == pytest.approx(1)
