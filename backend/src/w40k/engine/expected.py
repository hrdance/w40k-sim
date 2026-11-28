# Analytical expected damage.
# Targets 11th edition. 

from w40k.engine.dice import p_success
from w40k.engine.models import Model, Weapon

def wound_roll_needed(strength: int, toughness: int) -> int:
    # Returns D6 roll needed to wound.
    if strength >= 2 * toughness:
        return 2
    if strength > toughness:
        return 3
    if strength == toughness:
        return 4
    if 2 * strength <= toughness:
        return 6
    return 5

def save_roll_needed(target: Model, ap: int) -> int | None:
    # Finds relevant save roll needed, taking into account AP and invulnerable saves.
    armour = target.save - ap
    options = [armour] if armour <= 6 else []
    if target.inv_save is not None:
        options.append(target.inv_save)
    return min(options) if options else None

def expected_damage(weapon: Weapon, target: Model) -> float:
    # Expected damage from one weapon's attacks against one target model.
    p_hit = p_success(weapon.skill)
    p_wound = p_success(wound_roll_needed(weapon.strength, target.toughness))
    save = save_roll_needed(target, weapon.ap)
    p_fail_save = 1.0 if save is None else 1 - p_success(save)
    return weapon.attacks * p_hit * p_wound * p_fail_save * weapon.damage
