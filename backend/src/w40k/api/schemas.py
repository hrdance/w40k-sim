"""Pydantic request/response models.

These sit at the API boundary: they validate incoming JSON and convert it
into the engine's plain dataclasses, so the engine never imports Pydantic.
"""

from pydantic import BaseModel, Field

from w40k.engine.models import Model, Weapon

Roll = Field(ge=2, le=6, description="D6 roll needed, e.g. 3 means 3+")


class WeaponIn(BaseModel):
    name: str
    range: int = Field(ge=0)
    attacks: float = Field(ge=0)
    skill: int = Roll
    strength: int = Field(ge=1)
    ap: int = Field(le=0, description="Armour penetration, e.g. -1")
    damage: float = Field(ge=0)

    def to_engine(self) -> Weapon:
        return Weapon(**self.model_dump())


class ModelIn(BaseModel):
    name: str
    movement: int = Field(ge=0)
    toughness: int = Field(ge=1)
    save: int = Roll
    wounds: int = Field(ge=1)
    leadership: int = Roll
    obj_control: int = Field(ge=0)
    base_size: float = Field(gt=0)
    inv_save: int | None = Field(default=None, ge=2, le=6)

    def to_engine(self) -> Model:
        return Model(**self.model_dump())


class ExpectedDamageRequest(BaseModel):
    weapon: WeaponIn
    target: ModelIn


class ExpectedDamageResponse(BaseModel):
    expected_damage: float
    hit_on: int
    wound_on: int
    save_on: int | None   # None means the target gets no save
    p_hit: float
    p_wound: float
    p_fail_save: float


class Presets(BaseModel):
    weapons: list[WeaponIn]
    models: list[ModelIn]
