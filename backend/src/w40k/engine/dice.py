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


if __name__ == "__main__":
    roll = dice(n=1, d=6, modifier=0)
    print(f"Rolled {len(roll)}d6: {roll}")
