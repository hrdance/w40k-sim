# Analytical expected damage.
# Targets 11th edition. 

from dataclasses import dataclass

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

@dataclass(frozen=True)
class Breakdown:
    # Each step of the attack sequence, plus the result.
    hit_on: int | None      # None means the weapon hits automatically (Torrent)
    wound_on: int
    save_on: int | None     # None means the target gets no save
    p_hit: float
    p_wound: float
    p_fail_save: float
    expected_damage: float

def expected_breakdown(weapon: Weapon, target: Model) -> Breakdown:
    # Expected damage from one weapon's attacks against one target model, step by step.
    p_hit = 1.0 if weapon.skill is None else p_success(weapon.skill)
    wound_on = wound_roll_needed(weapon.strength, target.toughness)
    p_wound = p_success(wound_on)
    save_on = save_roll_needed(target, weapon.ap)
    p_fail_save = 1.0 if save_on is None else 1 - p_success(save_on)
    return Breakdown(
        hit_on=weapon.skill,
        wound_on=wound_on,
        save_on=save_on,
        p_hit=p_hit,
        p_wound=p_wound,
        p_fail_save=p_fail_save,
        expected_damage=weapon.attacks * p_hit * p_wound * p_fail_save * weapon.damage,
    )

def expected_damage(weapon: Weapon, target: Model) -> float:
    # Expected damage from one weapon's attacks against one target model.
    return expected_breakdown(weapon, target).expected_damage
