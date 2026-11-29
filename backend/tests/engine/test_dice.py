import pytest

from w40k.engine.dice import DiceExpr


@pytest.mark.parametrize(
    ("text", "expected", "average"),
    [
        ("3", DiceExpr(num=0, modifier=3), 3),
        ("D6", DiceExpr(num=1, sides=6), 3.5),
        ("d3", DiceExpr(num=1, sides=3), 2),
        ("2D6", DiceExpr(num=2, sides=6), 7),
        ("D6+3", DiceExpr(num=1, sides=6, modifier=3), 6.5),
        (" D3 + 3 ", DiceExpr(num=1, sides=3, modifier=3), 5),
    ],
)
def test_parse_and_average(text, expected, average):
    parsed = DiceExpr.parse(text)
    assert parsed == expected
    assert parsed.average() == average


@pytest.mark.parametrize("text", ["D6", "2D6", "D3+3", "4"])
def test_str_round_trips(text):
    assert str(DiceExpr.parse(text)) == text


@pytest.mark.parametrize("text", ["", "-", "lots", "D", "6D"])
def test_rejects_non_dice(text):
    with pytest.raises(ValueError):
        DiceExpr.parse(text)


def test_roll_is_in_range():
    expr = DiceExpr.parse("2D6+1")
    for _ in range(200):
        assert 3 <= expr.roll() <= 13
