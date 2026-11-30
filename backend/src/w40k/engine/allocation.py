"""Damage allocation across a whole unit, with overkill lost.

Each unsaved attack is allocated to the model that is already damaged, if
any, otherwise to the next model in the allocation order. Damage beyond what
that model has left is lost: two 3-damage hits on 2-wound models kill two
models, not three.

Because overkill depends on how the dice land, not just their averages, this
tracks the exact probability of every state the unit can be in (how many
models are destroyed, and how much damage the current one has taken), one
attack at a time. Saves are rolled against the model the attack is allocated
to, so units with mixed profiles are handled.
"""

from dataclasses import dataclass

from w40k.engine.dice import DiceExpr

Dist = dict[int, float]  # value -> probability

_EPSILON = 1e-15  # probabilities below this are dropped to keep things small


def dice_distribution(expr: DiceExpr) -> Dist:
    """Exact distribution of a dice expression, e.g. D3+1 -> {2: 1/3, 3: 1/3, 4: 1/3}."""
    dist: Dist = {expr.modifier: 1.0}
    face = {f: 1 / expr.sides for f in range(1, expr.sides + 1)}
    for _ in range(expr.num):
        dist = convolve(dist, face)
    return dist


def convolve(a: Dist, b: Dist) -> Dist:
    """Distribution of the sum of two independent values."""
    out: Dist = {}
    for x, px in a.items():
        for y, py in b.items():
            out[x + y] = out.get(x + y, 0.0) + px * py
    return out


def repeat(dist: Dist, times: int) -> Dist:
    """Distribution of the sum of `times` independent copies of `dist`."""
    total: Dist = {0: 1.0}
    for _ in range(times):
        total = convolve(total, dist)
    return total


@dataclass(frozen=True)
class AllocModel:
    """One model in the defending unit, in allocation order."""
    name: str
    wounds: int


@dataclass(frozen=True)
class AttackGroup:
    """All of one weapon's attacks: how many there are in total, and per
    model in the allocation order, the chance one attack gets through
    (hits, wounds and isn't saved)."""
    attacks: Dist
    p_unsaved: list[float]   # indexed like the unit's models
    damage: Dist


@dataclass(frozen=True)
class GroupResult:
    """The unit's expected state after this group and all before it."""
    expected_destroyed: float
    expected_wounds_lost: float


@dataclass(frozen=True)
class AllocationResult:
    groups: list[GroupResult]
    destroyed: list[float]   # destroyed[k] = P(exactly k models destroyed)

    @property
    def expected_destroyed(self) -> float:
        return sum(k * p for k, p in enumerate(self.destroyed))

    @property
    def p_wiped(self) -> float:
        return self.destroyed[-1]


# A state is (models destroyed, damage on the current model).
State = tuple[int, int]


def _one_attack(states: dict[State, float], models: list[AllocModel],
                p_unsaved: list[float], damage: Dist) -> dict[State, float]:
    out: dict[State, float] = {}
    n = len(models)
    for (dead, taken), p in states.items():
        if dead == n:  # nothing left to hit
            out[(dead, taken)] = out.get((dead, taken), 0.0) + p
            continue
        q = p_unsaved[dead]
        out[(dead, taken)] = out.get((dead, taken), 0.0) + p * (1 - q)
        wounds = models[dead].wounds
        for d, pd in damage.items():
            if d <= 0:
                key = (dead, taken)
            elif taken + d >= wounds:
                key = (dead + 1, 0)  # destroyed; the rest of the damage is lost
            else:
                key = (dead, taken + d)
            out[key] = out.get(key, 0.0) + p * q * pd
    return {s: p for s, p in out.items() if p > _EPSILON}


def _apply_group(states: dict[State, float], models: list[AllocModel],
                 group: AttackGroup) -> dict[State, float]:
    """Mix the states after 0, 1, 2... attacks, weighted by the chance of
    making that many attacks."""
    result: dict[State, float] = {}
    current = states
    most = max(group.attacks, default=0)
    for n in range(most + 1):
        if (pn := group.attacks.get(n, 0.0)) > 0:
            for s, p in current.items():
                result[s] = result.get(s, 0.0) + p * pn
        if n < most:
            current = _one_attack(current, models, group.p_unsaved, group.damage)
    return result


def _wounds_lost(state: State, cumulative: list[int]) -> int:
    dead, taken = state
    return cumulative[dead] + taken


def allocate(models: list[AllocModel], groups: list[AttackGroup]) -> AllocationResult:
    """Resolve each group's attacks in order against the unit."""
    if not models:
        raise ValueError("The defending unit has no models")
    cumulative = [0]
    for m in models:
        cumulative.append(cumulative[-1] + m.wounds)

    states: dict[State, float] = {(0, 0): 1.0}
    results = []
    for group in groups:
        states = _apply_group(states, models, group)
        results.append(GroupResult(
            expected_destroyed=sum(dead * p for (dead, _), p in states.items()),
            expected_wounds_lost=sum(_wounds_lost(s, cumulative) * p for s, p in states.items()),
        ))

    destroyed = [0.0] * (len(models) + 1)
    for (dead, _), p in states.items():
        destroyed[dead] += p
    return AllocationResult(results, destroyed)
