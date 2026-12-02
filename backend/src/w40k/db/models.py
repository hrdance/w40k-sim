"""SQLAlchemy tables for unit data.

The database is rebuilt from scratch on every import (see w40k.data.load), so
the schema is created with create_all() rather than migrations.
"""

from datetime import datetime

from sqlalchemy import ForeignKey
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    pass


class Faction(Base):
    __tablename__ = "factions"

    id: Mapped[str] = mapped_column(primary_key=True)
    name: Mapped[str]

    units: Mapped[list["Unit"]] = relationship(back_populates="faction")


class Unit(Base):
    """One datasheet."""

    __tablename__ = "units"

    id: Mapped[str] = mapped_column(primary_key=True)
    faction_id: Mapped[str] = mapped_column(ForeignKey("factions.id"), index=True)
    name: Mapped[str] = mapped_column(index=True)
    role: Mapped[str | None]
    link: Mapped[str | None]
    loadout: Mapped[str | None]       # default loadout as plain text, a line per section

    faction: Mapped[Faction] = relationship(back_populates="units")
    models: Mapped[list["UnitModel"]] = relationship(
        order_by="UnitModel.line", cascade="all, delete-orphan")
    weapons: Mapped[list["Weapon"]] = relationship(
        order_by="Weapon.id", cascade="all, delete-orphan")
    keywords: Mapped[list["UnitKeyword"]] = relationship(cascade="all, delete-orphan")
    costs: Mapped[list["UnitCost"]] = relationship(
        order_by="UnitCost.models", cascade="all, delete-orphan")
    default_wargear: Mapped[list["DefaultWargear"]] = relationship(
        order_by="DefaultWargear.id", cascade="all, delete-orphan")
    composition: Mapped[list["UnitComposition"]] = relationship(
        order_by="UnitComposition.id", cascade="all, delete-orphan")
    abilities: Mapped[list["UnitAbility"]] = relationship(
        order_by="UnitAbility.id", cascade="all, delete-orphan")

    def has_ability(self, name: str) -> bool:
        """Whether every model in the unit has this core ability."""
        return any(a.name.lower() == name.lower() and a.model is None for a in self.abilities)


class UnitModel(Base):
    """A model profile within a unit, e.g. the Sergeant. Named to avoid
    clashing with the engine's Model and Pydantic's BaseModel."""

    __tablename__ = "models"

    id: Mapped[int] = mapped_column(primary_key=True)
    unit_id: Mapped[str] = mapped_column(ForeignKey("units.id"), index=True)
    line: Mapped[int]
    name: Mapped[str]
    movement: Mapped[int | None]
    toughness: Mapped[int]
    save: Mapped[int]
    inv_save: Mapped[int | None]
    inv_save_note: Mapped[str | None]
    wounds: Mapped[int]
    leadership: Mapped[int | None]
    obj_control: Mapped[int | None]
    base_size: Mapped[str | None]


class Weapon(Base):
    """One weapon profile. Multi-mode weapons have one row per mode, sharing
    group_line, e.g. Bolt Rifle / Saturation and Bolt Rifle / Focused Fire."""

    __tablename__ = "weapons"

    id: Mapped[int] = mapped_column(primary_key=True)
    unit_id: Mapped[str] = mapped_column(ForeignKey("units.id"), index=True)
    group_line: Mapped[int]
    name: Mapped[str]
    profile: Mapped[str | None]
    type: Mapped[str]                 # "ranged" or "melee"
    range: Mapped[int | None]         # None for melee
    attacks: Mapped[str]              # dice expression, e.g. "D6+3"
    skill: Mapped[int | None]         # None for Torrent (auto-hit)
    strength: Mapped[int]
    ap: Mapped[int]
    damage: Mapped[str]               # dice expression

    keywords: Mapped[list["WeaponKeyword"]] = relationship(
        order_by="WeaponKeyword.id", cascade="all, delete-orphan")


class WeaponKeyword(Base):
    """A parsed weapon ability, e.g. "Sustained Hits D3" or "Anti-Infantry 4+"."""

    __tablename__ = "weapon_keywords"

    id: Mapped[int] = mapped_column(primary_key=True)
    weapon_id: Mapped[int] = mapped_column(ForeignKey("weapons.id"), index=True)
    name: Mapped[str] = mapped_column(index=True)   # "sustained hits", "anti"
    value: Mapped[str | None]                       # "D3", "4+", "1"
    target: Mapped[str | None]                      # Anti-X target, "infantry"
    condition: Mapped[str | None]                   # "non-monster/vehicle"
    raw: Mapped[str]                                # original wording


class UnitKeyword(Base):
    __tablename__ = "unit_keywords"

    id: Mapped[int] = mapped_column(primary_key=True)
    unit_id: Mapped[str] = mapped_column(ForeignKey("units.id"), index=True)
    keyword: Mapped[str] = mapped_column(index=True)
    is_faction_keyword: Mapped[bool]


class UnitCost(Base):
    __tablename__ = "unit_costs"

    id: Mapped[int] = mapped_column(primary_key=True)
    unit_id: Mapped[str] = mapped_column(ForeignKey("units.id"), index=True)
    models: Mapped[int]
    points: Mapped[int]


class DefaultWargear(Base):
    """A weapon some of a unit's models carry by default, parsed from the
    datasheet's loadout text, e.g. "Every Trooper is equipped with: 1 lasgun"."""

    __tablename__ = "default_wargear"

    id: Mapped[int] = mapped_column(primary_key=True)
    unit_id: Mapped[str] = mapped_column(ForeignKey("units.id"), index=True)
    model_line: Mapped[int | None]    # UnitModel.line; None = every model
    group_line: Mapped[int | None]    # Weapon.group_line (all its profiles); None = no match
    count: Mapped[int]                # how many each model carries
    raw_name: Mapped[str]             # as written in the loadout


class UnitComposition(Base):
    """How many of one model profile a unit has at one of its sizes, e.g. a
    5-model Intercessor Squad has 1 Intercessor Sergeant and 4 Intercessors."""

    __tablename__ = "unit_composition"

    id: Mapped[int] = mapped_column(primary_key=True)
    unit_id: Mapped[str] = mapped_column(ForeignKey("units.id"), index=True)
    size: Mapped[int]                 # unit size, matches UnitCost.models
    model_line: Mapped[int]           # UnitModel.line
    count: Mapped[int]


# Bump whenever the tables change. Each built database records it (SQLite's
# user_version), and a database built for another version is rebuilt on the
# next refresh, even if the export hasn't changed.
#   1: unit_abilities
SCHEMA_VERSION = 1


class ImportInfo(Base):
    """Single row describing which export this database was built from."""

    __tablename__ = "import_info"

    id: Mapped[int] = mapped_column(primary_key=True)
    source_stamp: Mapped[str]
    imported_at: Mapped[datetime]
    unit_count: Mapped[int]


class UnitAbility(Base):
    """A core ability, e.g. Stealth or Feel No Pain 5+."""

    __tablename__ = "unit_abilities"

    id: Mapped[int] = mapped_column(primary_key=True)
    unit_id: Mapped[str] = mapped_column(ForeignKey("units.id"), index=True)
    name: Mapped[str]
    parameter: Mapped[str | None]   # e.g. "5+"
    model: Mapped[str | None]       # None = every model; else only this model
