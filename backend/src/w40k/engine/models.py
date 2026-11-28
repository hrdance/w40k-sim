from dataclasses import dataclass

@dataclass(frozen=True)
class Weapon:
    name: str
    range: int
    attacks: float        # start with fixed values; add dice later
    attacks_dice_num: int | None = None
    attacks_dice_sides: int | None = None
    skill: int            # 3 means 3+
    strength: int
    ap: int               # e.g. -1
    damage: float

@dataclass(frozen=True)
class Model:
    name: str
    movement: int
    toughness: int
    save: int             # 3 means 3+
    inv_save: int | None = None
    wounds: int
    leadership: int       # 8 means 8+
    obj_control: int
    base_size: float