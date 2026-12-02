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
    hit_on: int | None    # None means the weapon hits automatically (Torrent)
    wound_on: int
    save_on: int | None   # None means the target gets no save
    p_hit: float
    p_wound: float
    p_fail_save: float


# --- Simulating units from the database -------------------------------------

class SimulateWeapon(BaseModel):
    weapon_id: int
    count: int = Field(default=1, ge=1, le=100, description="Models firing this weapon")


class SimulateRequest(BaseModel):
    attacker_id: str
    defender_id: str
    defender_size: int | None = Field(
        default=None, ge=1, description="Defending unit size in models; defaults to the smallest")
    weapons: list[SimulateWeapon] = Field(
        min_length=1, description="Resolved in this order, as damage carries between weapons")
    in_cover: bool = Field(
        default=False, description="Defender has the benefit of cover: ranged attacks' BS is worsened by 1. "
                                   "Always on for a defender with Stealth")
    half_range: bool = Field(
        default=False, description="Defender is within half range: Rapid Fire adds attacks, Melta adds damage")
    stationary: bool = Field(
        default=False, description="Attacker remained stationary (moved 3\" or less, unengaged): "
                                   "Heavy weapons get +1 to hit")
    charged: bool = Field(default=False, description="Attacker charged this turn: Lance weapons get +1 to wound")


class WeaponResult(ExpectedDamageResponse):
    """Hit/wound/save figures are against the first model attacks are
    allocated to. expected_damage is raw damage, overkill included."""

    weapon_id: int
    name: str
    profile: str | None
    count: int
    attacks: str          # as written on the datasheet, e.g. "D6"
    damage: str
    attacks_avg: float    # per model, after Rapid Fire, Blast and Cleave
    damage_avg: float     # after Melta
    in_cover: bool        # the defender's cover applied to this weapon (hit_on includes it)
    p_critical_hit: float      # chance of a critical hit per attack
    p_critical_wound: float    # chance of a critical wound per hit, after re-rolls
    expected_hits: float       # all models' attacks, Sustained Hits included
    expected_mortal_wounds: float   # critical wounds from Devastating Wounds (each deals D)
    abilities: list[str]       # abilities in effect against this target, as written
    not_modelled: list[str]    # abilities that could matter but aren't modelled
    expected_destroyed: float     # models this weapon destroys, after the ones before it
    expected_wounds_lost: float   # wounds it removes, overkill excluded


class DefenderModel(BaseModel):
    name: str
    count: int
    wounds: int


class SimulateResponse(BaseModel):
    attacker: str
    defender: str
    defender_size: int
    defender_models: list[DefenderModel]   # in the order attacks are allocated
    defender_wounds: int
    results: list[WeaponResult]
    total_expected_damage: float           # raw, overkill included
    expected_destroyed: float
    expected_wounds_lost: float
    p_wiped: float
    destroyed_distribution: list[float]    # [k] = chance exactly k models are destroyed
