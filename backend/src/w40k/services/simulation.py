"""Glue between the database and the engine: rows in, engine results out.

The defending unit is built model by model from its composition at the
chosen size, then every selected weapon's attacks are allocated against it
in turn (see w40k.engine.allocation), so overkill is lost and damage carries
from one weapon to the next.

Assumptions, until the 11th edition rules are checked:
- Attacks go to the rank and file first and leaders (Sergeant, Nob) last.
- The wound roll uses the toughness of the unit's most numerous model.
- Saves use the stats of the model the attack is allocated to.

Benefit of Cover (in_cover, or always for a Stealth unit) worsens each ranged
weapon's BS by 1, unless it has Ignores Cover. Weapon abilities are applied by
w40k.engine.abilities. See docs/rules-assumptions.md for both.
"""

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from w40k.api.schemas import DefenderModel, SimulateRequest, SimulateResponse, WeaponResult
from w40k.db.models import Unit, UnitModel, Weapon as WeaponRow
from w40k.engine.abilities import Ability, AttackProfile, Situation, build_profile, roll_odds, total_outcomes
from w40k.engine.allocation import AllocModel, AttackGroup, allocate
from w40k.engine.dice import p_success
from w40k.engine.expected import save_roll_needed
from w40k.engine.models import Model


class NotFound(Exception):
    pass


class InvalidRequest(Exception):
    pass


def _load_unit(session: Session, unit_id: str) -> Unit:
    stmt = select(Unit).where(Unit.id == unit_id).options(
        selectinload(Unit.models), selectinload(Unit.weapons).selectinload(WeaponRow.keywords),
        selectinload(Unit.costs), selectinload(Unit.composition), selectinload(Unit.abilities))
    unit = session.scalars(stmt).first()
    if unit is None:
        raise NotFound(f"No unit with id {unit_id!r}")
    return unit


def rank_and_file(models: list[UnitModel]) -> UnitModel:
    # Fewest wounds, and on a tie the later line, since leaders (Sergeant,
    # Nob) usually come first or have more wounds.
    return min(models, key=lambda m: (m.wounds, -m.line))


def unit_sizes(unit: Unit) -> list[int]:
    return [c.models for c in unit.costs] or [len(unit.models)]


def model_counts(unit: Unit, size: int) -> dict[int, int]:
    """How many of each model profile (by line) a unit of this size has: from
    its composition where that was read, otherwise one of each named model
    and the rest rank and file. The frontend's modelCounts does the same."""
    known = {c.model_line: c.count for c in unit.composition if c.size == size}
    if known:
        return {m.line: known.get(m.line, 0) for m in unit.models}
    counts = {m.line: 1 for m in unit.models}
    counts[rank_and_file(unit.models).line] = max(1, size - (len(unit.models) - 1))
    return counts


def allocation_order(unit: Unit, counts: dict[int, int]) -> list[UnitModel]:
    """Profiles in the order attacks go to them: the most numerous (rank and
    file) first, so leaders are last."""
    present = [m for m in unit.models if counts.get(m.line, 0) > 0]
    return sorted(present, key=lambda m: (-counts[m.line], m.wounds, -m.line))


def to_engine_model(row: UnitModel) -> Model:
    return Model(
        name=row.name,
        movement=row.movement or 0,
        toughness=row.toughness,
        save=row.save,
        wounds=row.wounds,
        leadership=row.leadership or 0,
        obj_control=row.obj_control or 0,
        base_size=0.0,
        inv_save=row.inv_save,
    )


def weapon_profile(row: WeaponRow, situation: Situation) -> AttackProfile:
    return build_profile(
        weapon_type=row.type,
        attacks=row.attacks,
        skill=row.skill,
        strength=row.strength,
        damage=row.damage,
        abilities=[Ability(k.name, k.value, k.target, k.condition, k.raw) for k in row.keywords],
        situation=situation,
    )


def p_fail_save(model: Model, ap: int) -> float:
    save_on = save_roll_needed(model, ap)
    return 1.0 if save_on is None else 1 - p_success(save_on)


def _mean(dist: dict[int, float]) -> float:
    return sum(v * p for v, p in dist.items())


def simulate(session: Session, req: SimulateRequest) -> SimulateResponse:
    attacker = _load_unit(session, req.attacker_id)
    defender = _load_unit(session, req.defender_id)

    if not defender.models:
        raise InvalidRequest(f"{defender.name} has no model profiles")
    size = req.defender_size or unit_sizes(defender)[0]
    if size not in unit_sizes(defender):
        raise InvalidRequest(f"{defender.name} can't be {size} models "
                             f"(sizes: {', '.join(map(str, unit_sizes(defender)))})")
    counts = model_counts(defender, size)
    order = allocation_order(defender, counts)

    # One engine model per actual model in the unit, in allocation order.
    models = [to_engine_model(row) for row in order for _ in range(counts[row.line])]
    toughness = models[0].toughness  # the most numerous profile comes first

    # Stealth (24.33): a unit whose models all have it always has the benefit
    # of cover against ranged attacks.
    situation = Situation(
        defender_size=size,
        defender_keywords=frozenset(k.keyword.lower() for k in defender.keywords),
        in_cover=req.in_cover or defender.has_ability("stealth"),
        half_range=req.half_range,
        stationary=req.stationary,
        charged=req.charged,
    )

    weapons = {w.id: w for w in attacker.weapons}
    rows = []
    for sel in req.weapons:
        row = weapons.get(sel.weapon_id)
        if row is None:
            raise InvalidRequest(f"Weapon {sel.weapon_id} doesn't belong to {attacker.name}")
        rows.append((row, sel.count))

    # Hit, wound and save figures are shown against the first model attacks
    # go to, with the unit's toughness.
    first = models[0]
    prepared = []
    for row, count in rows:
        profile = weapon_profile(row, situation)
        fail_first = p_fail_save(first, row.ap)
        outcomes = total_outcomes(profile, count, toughness, fail_first)
        group = AttackGroup(outcomes, [p_fail_save(m, row.ap) for m in models], profile.damage)
        prepared.append((row, count, profile, fail_first, outcomes, group))

    outcome = allocate([AllocModel(m.name, m.wounds) for m in models], [g for *_, g in prepared])

    results = []
    destroyed_before = wounds_before = 0.0
    for (row, count, profile, fail_first, outcomes, _), after in zip(prepared, outcome.groups):
        odds = roll_odds(profile, toughness)
        attacks_avg = _mean(profile.attacks)
        sustained = _mean(profile.sustained) if profile.sustained else 0.0
        damage_avg = _mean(profile.damage)
        saves = sum(w * p for (w, _), p in outcomes.items())
        mortals = sum(m * p for (_, m), p in outcomes.items())
        save_on = save_roll_needed(first, row.ap)
        results.append(WeaponResult(
            weapon_id=row.id,
            name=row.name,
            profile=row.profile,
            count=count,
            attacks=row.attacks,
            damage=row.damage,
            attacks_avg=attacks_avg,
            damage_avg=damage_avg,
            in_cover=profile.in_cover,
            hit_on=odds.hit_on,
            wound_on=odds.wound_on,
            save_on=save_on,
            p_hit=odds.p_hit,
            p_wound=odds.p_wound,
            p_fail_save=fail_first,
            p_critical_hit=odds.p_critical_hit,
            p_critical_wound=odds.p_critical_wound,
            expected_hits=count * attacks_avg * (odds.p_hit + odds.p_critical_hit * sustained),
            expected_mortal_wounds=mortals,
            expected_damage=(saves * fail_first + mortals) * damage_avg,
            expected_destroyed=after.expected_destroyed - destroyed_before,
            expected_wounds_lost=after.expected_wounds_lost - wounds_before,
            abilities=profile.applied,
            not_modelled=profile.not_modelled,
        ))
        destroyed_before, wounds_before = after.expected_destroyed, after.expected_wounds_lost

    return SimulateResponse(
        attacker=attacker.name,
        defender=defender.name,
        defender_size=size,
        defender_models=[DefenderModel(name=r.name, count=counts[r.line], wounds=r.wounds) for r in order],
        defender_wounds=sum(m.wounds for m in models),
        results=results,
        total_expected_damage=sum(r.expected_damage for r in results),
        expected_destroyed=outcome.expected_destroyed,
        expected_wounds_lost=wounds_before,
        p_wiped=outcome.p_wiped,
        destroyed_distribution=outcome.destroyed,
    )
