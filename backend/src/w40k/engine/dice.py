import re
from dataclasses import dataclass
from random import randint


def dice(n: int = 1, d: int = 6, modifier: int = 0) -> list[int]:
    """Roll n dice with d sides, adding modifier to each. Returns the results."""
    return [randint(1, d) + modifier for _ in range(n)]


def p_success(target: int) -> float:
    """Probability of rolling target+ on a D6.

    An unmodified 1 always fails and an unmodified 6 always succeeds,
    so the result is clamped to between 2+ and 6+.
    """
    target = min(max(target, 2), 6)
    return (7 - target) / 6


_DICE_RE = re.compile(r"^(?:(\d*)D(\d+))?(?:\+?(\d+))?$")


@dataclass(frozen=True)
class DiceExpr:
    """A value like "3", "D6", "2D6" or "D3+3": num dice of `sides`, plus modifier."""

    num: int = 0
    sides: int = 6
    modifier: int = 0

    @classmethod
    def parse(cls, text: str) -> "DiceExpr":
        cleaned = text.strip().upper().replace(" ", "")
        m = _DICE_RE.fullmatch(cleaned)
        if not cleaned or not m or (m[2] is None and m[3] is None):
            raise ValueError(f"Not a dice expression: {text!r}")
        if m[2] is None:  # plain number, e.g. "3"
            return cls(num=0, modifier=int(m[3]))
        return cls(num=int(m[1] or 1), sides=int(m[2]), modifier=int(m[3] or 0))

    def average(self) -> float:
        return self.num * (self.sides + 1) / 2 + self.modifier

    def roll(self) -> int:
        return sum(dice(self.num, self.sides)) + self.modifier

    def __str__(self) -> str:
        if self.num == 0:
            return str(self.modifier)
        dice_part = f"{self.num if self.num > 1 else ''}D{self.sides}"
        return f"{dice_part}+{self.modifier}" if self.modifier else dice_part


if __name__ == "__main__":
    roll = dice(n=1, d=6, modifier=0)
    print(f"Rolled {len(roll)}d6: {roll}")
