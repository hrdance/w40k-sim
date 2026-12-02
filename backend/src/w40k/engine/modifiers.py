# Changes to characteristics and rolls from rules like Benefit of Cover.
# See docs/rules-assumptions.md for the rulebook sections these follow.

MIN_SKILL = 2   # BS/WS can't be improved to 1+ or better
MAX_SKILL = 6   # or worsened to 7+ or worse (Rules Appendix 02.02.01)


def worsen_skill(skill: int | None, by: int = 1) -> int | None:
    """Worsen a BS or WS characteristic by `by`, e.g. 3+ -> 4+.

    None (Torrent, which hits automatically) stays None. The result stays
    between 2+ and 6+. This changes the characteristic, so the -1/+1 cap on
    hit roll modifiers doesn't apply to it.
    """
    if skill is None:
        return None
    return min(max(skill + by, MIN_SKILL), MAX_SKILL)


def cover_applies(weapon_type: str, weapon_keywords: set[str]) -> bool:
    """Whether a defender with the benefit of cover gets it against this
    weapon: ranged attacks only, and not against Ignores Cover (24.18).
    Psychic weapons may ignore modifiers to their BS (24.29), so they do."""
    return weapon_type == "ranged" and not weapon_keywords & {"ignores cover", "psychic"}


def skill_against(skill: int | None, weapon_type: str, weapon_keywords: set[str],
                  in_cover: bool) -> int | None:
    """The BS/WS an attack uses against a defender that may be in cover
    (Core Rules 13.08: each ranged attack's BS is worsened by 1)."""
    if in_cover and cover_applies(weapon_type, weapon_keywords):
        return worsen_skill(skill, 1)
    return skill
