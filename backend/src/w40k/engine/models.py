from dataclasses import dataclass

# Fields with default values must come after fields without them,
# otherwise Python raises a TypeError when the class is defined.


@dataclass(frozen=True)
class Weapon:
    name: str
    range: int
    attacks: float        # start with fixed values; add dice later
    skill: int | None     # 3 means 3+; None for Torrent weapons, which always hit
    strength: int
    ap: int               # e.g. -1
    damage: float
    attacks_dice_num: int | None = None
    attacks_dice_sides: int | None = None


@dataclass(frozen=True)
class Model:
    name: str
    movement: int
    toughness: int
    save: int             # 3 means 3+
    wounds: int
    leadership: int       # 8 means 8+
    obj_control: int
    base_size: float
    inv_save: int | None = None
