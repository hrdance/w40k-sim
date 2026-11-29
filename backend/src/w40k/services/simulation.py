"""Glue between the database and the engine: rows in, engine results out.

The engine works with plain numbers, so dice values like "D6" are turned
into their averages here. That is exact for expected damage, because the
average of a product of independent values is the product of their averages.
"""

from sqlalchemy.orm import Session, selectinload
from sqlalchemy import select

from w40k.api.schemas import SimulateRequest, SimulateResponse, WeaponResult
from w40k.db.models import Unit, UnitModel, Weapon as WeaponRow
from w40k.engine.dice import DiceExpr
from w40k.engine.expected import expected_breakdown
from w40k.engine.models import Model, Weapon


class NotFound(Exception):
    pass


class InvalidRequest(Exception):
    pass


def _load_unit(session: Session, unit_id: str) -> Unit:
    stmt = select(Unit).where(Unit.id == unit_id).options(
        selectinload(Unit.models), selectinload(Unit.weapons))
    unit = session.scalars(stmt).first()
    if unit is None:
        raise NotFound(f"No unit with id {unit_id!r}")
    return unit


def default_target(models: list[UnitModel]) -> UnitModel:
    # The rank-and-file profile: fewest wounds, and on a tie the later line,
    # since leaders (Sergeant, Nob) usually come first or have more wounds.
    return min(models, key=lambda m: (m.wounds, -m.line))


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


def to_engine_weapon(row: WeaponRow) -> Weapon:
    return Weapon(
        name=row.name,
        range=row.range or 0,
        attacks=DiceExpr.parse(row.attacks).average(),
        skill=row.skill,
        strength=row.strength,
        ap=row.ap,
        damage=DiceExpr.parse(row.damage).average(),
    )


def simulate(session: Session, req: SimulateRequest) -> SimulateResponse:
    attacker = _load_unit(session, req.attacker_id)
    defender = _load_unit(session, req.defender_id)

    if not defender.models:
        raise InvalidRequest(f"{defender.name} has no model profiles")
    if req.defender_model_line is None:
        target_row = default_target(defender.models)
    else:
        target_row = next((m for m in defender.models if m.line == req.defender_model_line), None)
        if target_row is None:
            raise InvalidRequest(f"{defender.name} has no model on line {req.defender_model_line}")
    target = to_engine_model(target_row)

    weapons = {w.id: w for w in attacker.weapons}
    results = []
    for sel in req.weapons:
        row = weapons.get(sel.weapon_id)
        if row is None:
            raise InvalidRequest(f"Weapon {sel.weapon_id} doesn't belong to {attacker.name}")
        weapon = to_engine_weapon(row)
        b = expected_breakdown(weapon, target)
        results.append(WeaponResult(
            weapon_id=row.id,
            name=row.name,
            profile=row.profile,
            count=sel.count,
            attacks=row.attacks,
            damage=row.damage,
            attacks_avg=weapon.attacks,
            damage_avg=weapon.damage,
            hit_on=b.hit_on,
            wound_on=b.wound_on,
            save_on=b.save_on,
            p_hit=b.p_hit,
            p_wound=b.p_wound,
            p_fail_save=b.p_fail_save,
            expected_damage=b.expected_damage * sel.count,
        ))

    return SimulateResponse(
        attacker=attacker.name,
        defender=defender.name,
        target_model=target_row.name,
        results=results,
        total_expected_damage=sum(r.expected_damage for r in results),
    )
