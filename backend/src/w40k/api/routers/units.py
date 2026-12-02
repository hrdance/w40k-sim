from typing import Annotated

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, ConfigDict
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from w40k.api.deps import SessionDep
from w40k.db.models import Faction, Unit, Weapon

router = APIRouter(prefix="/api")


class Out(BaseModel):
    model_config = ConfigDict(from_attributes=True)  # build from ORM objects


class FactionOut(Out):
    id: str
    name: str


class UnitSummary(Out):
    id: str
    name: str
    faction_id: str
    role: str | None


class ModelOut(Out):
    line: int
    name: str
    movement: int | None
    toughness: int
    save: int
    inv_save: int | None
    inv_save_note: str | None
    wounds: int
    leadership: int | None
    obj_control: int | None
    base_size: str | None


class WeaponKeywordOut(Out):
    name: str
    value: str | None
    target: str | None
    condition: str | None
    raw: str


class WeaponOut(Out):
    id: int
    group_line: int
    name: str
    profile: str | None
    type: str
    range: int | None
    attacks: str
    skill: int | None
    strength: int
    ap: int
    damage: str
    keywords: list[WeaponKeywordOut]


class UnitKeywordOut(Out):
    keyword: str
    is_faction_keyword: bool


class CostOut(Out):
    models: int
    points: int


class DefaultWargearOut(Out):
    model_line: int | None   # None = every model
    group_line: int | None   # matches WeaponOut.group_line; None = not matched
    count: int
    raw_name: str


class CompositionOut(Out):
    size: int        # matches CostOut.models
    model_line: int  # matches ModelOut.line
    count: int


class AbilityOut(Out):
    name: str                # a core ability, e.g. "Stealth"
    parameter: str | None    # e.g. "5+" for Feel No Pain
    model: str | None        # None = every model in the unit; else only this model


class UnitDetail(UnitSummary):
    link: str | None
    loadout: str | None
    models: list[ModelOut]
    weapons: list[WeaponOut]
    keywords: list[UnitKeywordOut]
    costs: list[CostOut]
    default_wargear: list[DefaultWargearOut]
    composition: list[CompositionOut]  # empty if the datasheet's couldn't be read
    abilities: list[AbilityOut]        # core abilities only


@router.get("/factions")
def list_factions(session: SessionDep) -> list[FactionOut]:
    rows = session.scalars(select(Faction).order_by(Faction.name))
    return [FactionOut.model_validate(f) for f in rows]


@router.get("/units")
def list_units(
    session: SessionDep,
    faction_id: str | None = None,
    q: Annotated[str | None, Query(description="Case-insensitive name search")] = None,
    limit: Annotated[int, Query(ge=1, le=2000)] = 500,
) -> list[UnitSummary]:
    stmt = select(Unit).order_by(Unit.name).limit(limit)
    if faction_id:
        stmt = stmt.where(Unit.faction_id == faction_id)
    if q:
        stmt = stmt.where(Unit.name.ilike(f"%{q}%"))
    return [UnitSummary.model_validate(u) for u in session.scalars(stmt)]


@router.get("/units/{unit_id}")
def get_unit(unit_id: str, session: SessionDep) -> UnitDetail:
    stmt = (
        select(Unit)
        .where(Unit.id == unit_id)
        .options(
            selectinload(Unit.models),
            selectinload(Unit.weapons).selectinload(Weapon.keywords),
            selectinload(Unit.keywords),
            selectinload(Unit.costs),
            selectinload(Unit.default_wargear),
            selectinload(Unit.composition),
            selectinload(Unit.abilities),
        )
    )
    unit = session.scalars(stmt).first()
    if unit is None:
        raise HTTPException(404, f"No unit with id {unit_id!r}")
    return UnitDetail.model_validate(unit)
