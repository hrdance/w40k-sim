"""Weapon abilities (Core Rules section 24) and what one attack can lead to.

An attack's outcome is summed up as (saves, mortals):
- saves: wounds that go on to a saving throw (normal wounds, including the
  automatic wounds from Lethal Hits);
- mortals: critical wounds from a Devastating Wounds weapon, which skip the
  save and deal mortal wounds equal to the weapon's damage after the normal
  damage (24.10).

Each attack's hits and wounds are rolled independently, so the outcome of
all a weapon's attacks is the sum over attacks. See docs/rules-assumptions.md
for how each ability is read.
"""

from dataclasses import dataclass, field

from w40k.engine.allocation import Dist, Joint, convolve, convolve_joint, dice_distribution, repeat
from w40k.engine.dice import DiceExpr, p_success
from w40k.engine.expected import wound_roll_needed
from w40k.engine.modifiers import skill_against

CRITICAL = 6  # an unmodified 6 is a critical hit or wound, unless Anti says otherwise

# Abilities that change damage but aren't modelled, and those that don't
# change the damage of one round of attacks at all.
NOT_MODELLED = {"precision", "hazardous", "indirect fire", "conversion"}
NO_EFFECT = {"assault", "pistol", "close-quarters", "one shot", "extra attacks", "torrent", "ignores cover"}


@dataclass(frozen=True)
class Ability:
    """One parsed weapon ability, as stored in weapon_keywords."""
    name: str                     # "sustained hits", "anti"
    value: str | None = None      # "D3", "4+", "1"
    target: str | None = None     # Anti-X's X, e.g. "infantry"
    condition: str | None = None  # "LETHAL HITS: non-MONSTER/VEHICLE" -> "non-monster/vehicle"
    raw: str = ""


@dataclass(frozen=True)
class Situation:
    """What the rules need to know about the attack beyond the datasheets."""
    defender_size: int                      # models in the target unit, for Blast and Cleave
    defender_keywords: frozenset[str]       # lower case
    in_cover: bool = False
    half_range: bool = False                # Rapid Fire, Melta (24.30, 24.25)
    stationary: bool = False                # Heavy (24.16)
    charged: bool = False                   # Lance (24.21)


def keyword_matches(spec: str, keywords: frozenset[str]) -> bool:
    """Whether a unit with `keywords` matches a rule's keyword spec, such as
    "infantry", "monster/vehicle" (either) or "non-monster/vehicle" (neither)."""
    spec = spec.strip().lower()
    negate = spec.startswith("non-")
    if negate:
        spec = spec[4:]
    any_match = any(k.strip() in keywords for k in spec.split("/"))
    return not any_match if negate else any_match


@dataclass(frozen=True)
class AttackProfile:
    """One weapon's attacks after its abilities and the situation."""
    attacks: Dist                 # attack dice for one model with this weapon
    skill: int | None             # BS/WS after cover; None hits automatically (Torrent)
    hit_modifier: int             # +1 from Heavy
    sustained: Dist | None        # extra hits on a critical hit
    lethal: bool
    strength: int
    wound_modifier: int           # +1 from Lance
    critical_wound: int           # unmodified roll that's a critical wound (Anti)
    twin_linked: bool
    devastating: bool
    damage: Dist                  # D, after Melta
    in_cover: bool                # the defender's cover affects these attacks
    applied: list[str] = field(default_factory=list)       # abilities in effect, as written
    not_modelled: list[str] = field(default_factory=list)  # abilities that would matter but aren't modelled


def _number(value: str | None, default: int = 1) -> int:
    try:
        return int(value) if value else default
    except ValueError:
        return default


def _dice(value: str | None) -> Dist:
    """A dice-valued ability number such as "1" or "D3"; missing means 1."""
    try:
        return dice_distribution(DiceExpr.parse(value or "1"))
    except ValueError:
        return {1: 1.0}


def _shift(dist: Dist, by: int) -> Dist:
    return {v + by: p for v, p in dist.items()}


def build_profile(*, weapon_type: str, attacks: str, skill: int | None, strength: int, damage: str,
                  abilities: list[Ability], situation: Situation) -> AttackProfile:
    """Apply a weapon's abilities. Duplicate abilities don't stack (24.02):
    the first one that applies to the target is used."""
    keywords = situation.defender_keywords
    names = {a.name for a in abilities}
    applied: list[str] = []
    not_modelled: list[str] = []
    chosen: dict[str, Ability] = {}
    for a in abilities:
        # "LETHAL HITS: VEHICLE" only applies against VEHICLE units (24.01).
        if a.condition and not keyword_matches(a.condition, keywords):
            continue
        if a.name == "anti" and not (a.target and keyword_matches(a.target, keywords)):
            continue
        chosen.setdefault(a.name, a)

    def use(name: str) -> Ability | None:
        a = chosen.get(name)
        if a is not None:
            applied.append(a.raw or a.name)
        return a

    attack_dist = dice_distribution(DiceExpr.parse(attacks))
    damage_dist = dice_distribution(DiceExpr.parse(damage))
    ranged = weapon_type == "ranged"

    # Extra attack dice (gathered at 04.03).
    if situation.half_range and ranged and (a := use("rapid fire")):
        attack_dist = convolve(attack_dist, _dice(a.value))
    per_five = situation.defender_size // 5
    for name in ("blast", "cleave"):
        if per_five and (a := use(name)):
            attack_dist = _shift(attack_dist, _number(a.value) * per_five)
    if situation.half_range and ranged and (a := use("melta")):
        damage_dist = _shift(damage_dist, _number(a.value))

    hit_modifier = 1 if ranged and situation.stationary and use("heavy") else 0
    wound_modifier = 1 if situation.charged and use("lance") else 0
    anti = use("anti")
    critical_wound = min(CRITICAL, _number(anti.value.rstrip("+"), CRITICAL)) if anti and anti.value else CRITICAL

    effective_skill = skill_against(skill, weapon_type, names, situation.in_cover)
    in_cover = effective_skill != skill
    sustained = lethal = None
    if skill is not None:  # automatic hits are never critical (01.05.01)
        sustained = _dice(chosen["sustained hits"].value) if use("sustained hits") else None
        lethal = use("lethal hits")
    twin = use("twin-linked")
    devastating = use("devastating wounds")
    if ("psychic" in names and "ignores cover" not in names and situation.in_cover and ranged
            and skill is not None):
        applied.append("Psychic")  # it ignored the cover modifier

    for a in abilities:
        if a.name in NOT_MODELLED and (a.raw or a.name) not in not_modelled:
            not_modelled.append(a.raw or a.name)

    return AttackProfile(
        attacks=attack_dist,
        skill=effective_skill,
        hit_modifier=hit_modifier,
        sustained=sustained,
        lethal=lethal is not None,
        strength=strength,
        wound_modifier=wound_modifier,
        critical_wound=critical_wound,
        twin_linked=twin is not None,
        devastating=devastating is not None,
        damage=damage_dist,
        in_cover=in_cover,
        applied=applied,
        not_modelled=not_modelled,
    )


@dataclass(frozen=True)
class RollOdds:
    """Chances for one hit roll and one wound roll, abilities included."""
    hit_on: int | None       # roll needed after modifiers; None for automatic hits
    p_hit: float             # any hit, critical or not
    p_critical_hit: float
    wound_on: int
    p_wound: float           # any wound, after re-rolls
    p_critical_wound: float  # after re-rolls


def roll_odds(profile: AttackProfile, toughness: int) -> RollOdds:
    if profile.skill is None:
        hit_on, p_hit, p_crit_hit = None, 1.0, 0.0
    else:
        # A modifier changes the roll, not the BS; an unmodified 1 still
        # fails and a 6 still hits.
        hit_on = min(max(profile.skill - profile.hit_modifier, 2), 6)
        p_hit = p_success(hit_on)
        p_crit_hit = (7 - CRITICAL) / 6

    wound_on = min(max(wound_roll_needed(profile.strength, toughness) - profile.wound_modifier, 2), 6)
    # A critical wound always wounds, so Anti can lower the roll needed.
    p_wound = p_success(min(wound_on, profile.critical_wound))
    p_crit_wound = (7 - profile.critical_wound) / 6
    if profile.twin_linked:
        # Re-roll each failed wound roll (only failures; see the docs).
        again = 1 + (1 - p_wound)
        p_wound, p_crit_wound = p_wound * again, p_crit_wound * again
    return RollOdds(hit_on, p_hit, p_crit_hit, wound_on, p_wound, p_crit_wound)


def attack_outcomes(profile: AttackProfile, toughness: int, p_fail_save: float) -> Joint:
    """Distribution of (saves, mortals) from one attack die.

    p_fail_save is the chance the first model attacks go to fails its save;
    it's only used to decide whether to take Lethal Hits' automatic wound
    when rolling could do better (a Devastating Wounds weapon with Anti).
    """
    odds = roll_odds(profile, toughness)

    # One hit's wound roll.
    p_normal = odds.p_wound - (odds.p_critical_wound if profile.devastating else 0.0)
    p_mortal = odds.p_critical_wound if profile.devastating else 0.0
    hit: Joint = {(0, 0): 1 - p_normal - p_mortal, (1, 0): p_normal, (0, 1): p_mortal}
    hit = {k: p for k, p in hit.items() if p > 0}

    def hits(n: int) -> Joint:
        out: Joint = {(0, 0): 1.0}
        for _ in range(n):
            out = convolve_joint(out, hit)
        return out

    # Lethal Hits is optional: take the automatic wound unless rolling is
    # expected to do more.
    take_lethal = profile.lethal and p_fail_save >= p_normal * p_fail_save + p_mortal

    out: Joint = {}

    def add(dist: Joint, weight: float) -> None:
        for k, p in dist.items():
            out[k] = out.get(k, 0.0) + p * weight

    p_crit = odds.p_critical_hit
    add({(0, 0): 1.0}, 1 - odds.p_hit)
    add(hits(1), odds.p_hit - p_crit)
    if p_crit > 0:
        extra = profile.sustained or {0: 1.0}
        for n, pn in extra.items():
            others = hits(n)
            if take_lethal:
                add({(s + 1, m): p for (s, m), p in others.items()}, p_crit * pn)
            else:
                add(convolve_joint(hits(1), others), p_crit * pn)
    return out


def total_outcomes(profile: AttackProfile, models_firing: int, toughness: int, p_fail_save: float) -> Joint:
    """Distribution of (saves, mortals) from all of a weapon's attacks."""
    per_attack = attack_outcomes(profile, toughness, p_fail_save)
    attacks = repeat(profile.attacks, models_firing)
    out: Joint = {}
    current: Joint = {(0, 0): 1.0}
    most = max(attacks, default=0)
    for n in range(most + 1):
        if (pn := attacks.get(n, 0.0)) > 0:
            for k, p in current.items():
                out[k] = out.get(k, 0.0) + p * pn
        if n < most:
            current = convolve_joint(current, per_attack)
    return out
