from fastapi import APIRouter

from w40k.api.schemas import (
    ExpectedDamageRequest,
    ExpectedDamageResponse,
    ModelIn,
    Presets,
    WeaponIn,
)
from w40k.engine.dice import p_success
from w40k.engine.expected import expected_damage, save_roll_needed, wound_roll_needed

router = APIRouter(prefix="/api")

# Hardcoded sample data until the database and importer exist.
# Stats are illustrative; check them against the current datasheets.
PRESETS = Presets(
    weapons=[
        WeaponIn(name="Bolt rifle", range=24, attacks=2, skill=3,
                 strength=4, ap=-1, damage=1),
    ],
    models=[
        ModelIn(name="Intercessor", movement=6, toughness=4, save=3,
                wounds=2, leadership=6, obj_control=2, base_size=32),
    ],
)


@router.get("/presets")
def get_presets() -> Presets:
    return PRESETS


@router.post("/expected-damage")
def post_expected_damage(req: ExpectedDamageRequest) -> ExpectedDamageResponse:
    weapon = req.weapon.to_engine()
    target = req.target.to_engine()

    wound_on = wound_roll_needed(weapon.strength, target.toughness)
    save_on = save_roll_needed(target, weapon.ap)

    return ExpectedDamageResponse(
        expected_damage=expected_damage(weapon, target),
        hit_on=weapon.skill,
        wound_on=wound_on,
        save_on=save_on,
        p_hit=p_success(weapon.skill),
        p_wound=p_success(wound_on),
        p_fail_save=1.0 if save_on is None else 1 - p_success(save_on),
    )
