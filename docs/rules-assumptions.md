# Rules assumptions

How the engine reads the 11th edition rules, one entry per rule, with the
section it comes from. Section numbers are from the 11th edition Core Rules
(June 2026), read on Wahapedia's copy. Mark anything not yet checked against
the text.

## Benefit of Cover

**Rule (Core Rules 13.08):** each time a *ranged* attack targets a unit that
has the benefit of cover against it, that attack's BS is worsened by 1.

**How the app models it:**

- A "Benefit of Cover" toggle on the defender's card, shown only in the
  shooting phase. Whether a unit has cover depends on the table, so the user
  decides; the app doesn't work it out from keywords or terrain.
- **Stealth** (24.33): if every model in the defending unit has Stealth, it
  always has cover against ranged attacks. The API applies it automatically,
  and the card shows a note in place of the toggle. "Every model" is read as
  the core ability being listed for the whole datasheet, not for one model.
  Stealth given by an aura, a psychic power or wargear (free-text abilities)
  isn't picked up; use the toggle for those.
- It applies to the whole defending unit and every ranged weapon equally.
  The rules check cover per attacking model (04.03 FAQ), so in a real game
  some attackers can have line of sight past the cover and others not.
- Melee attacks are never affected.
- Weapons with **Ignores Cover** (24.18) are not affected.
- **Psychic** weapons (24.29) may ignore modifiers to their BS, so they're
  not affected either: the app always takes that option.
- **Torrent** weapons (24.37) hit automatically, so cover does nothing.
- It changes the BS characteristic, not the hit roll. So:
  - BS can't be worsened past 6+ (Rules Appendix 02.02.01: no characteristic
    of 7+ or worse). A BS 6+ weapon still hits on 6s in cover.
  - The ±1 cap on hit roll modifiers (02.02.01) doesn't apply to it, so it
    will stack with a future −1 to hit (once modifiers are modelled).
- Code: `backend/src/w40k/engine/modifiers.py`.

**Not modelled yet:**

- **Indirect Fire** (10.07): the target always has cover, and other limits
  apply to the hit roll.

**Checked:** the 13.08 wording comes from a summary of the page, not text read
word for word. Read 13.08 itself before building more on it.

## Weapon abilities

**Rules (Core Rules section 24)**, read on Wahapedia's copy, June 2026.
Code: `backend/src/w40k/engine/abilities.py`, with mortal wounds applied in
`backend/src/w40k/engine/allocation.py`.

**General:**

- **Critical hits and wounds** (05.01.01): taken as an unmodified 6, except
  where Anti lowers the critical wound roll. The page's tables didn't show
  the numbers in text, so this is **not yet checked** against the rules.
- **Keyword-scoped abilities** (24.01), such as "Lethal Hits: non-Monster/Vehicle",
  only apply against a unit with (or, for `non-`, without) the keyword.
  `monster/vehicle` means either one. The defender's keywords include its
  faction keywords.
- **Duplicates** (24.02) aren't cumulative. The first one listed that applies
  to the target is used, though the rules let the player choose.
- **Automatic hits** (Torrent) are never critical (01.05.01), so Sustained
  Hits and Lethal Hits do nothing on them.
- **Modifiers:** an unmodified 1 always fails and a 6 always succeeds, and the
  roll needed stays between 2+ and 6+. Only one +1 per roll can come from
  abilities so far, so the ±1 cap (02.02.01) never matters yet.
- **Situation:** the attacker card asks for what the datasheets can't tell:
  within half range (Rapid Fire, Melta), remained stationary (Heavy) and
  charged this turn (Lance). Each toggle only shows when a weapon in the
  current phase has the ability.

**Abilities modelled:**

| Ability | Section | How the app reads it |
| --- | --- | --- |
| Sustained Hits X | 24.36 | A critical hit scores X extra hits (X can be D3). The extra hits aren't critical; the rules don't say, so this is an assumption. |
| Lethal Hits | 24.23 | A critical hit wounds automatically, so it can't be a critical wound. It's optional: the app takes it unless rolling is expected to do more, as with Anti and Devastating Wounds. |
| Devastating Wounds | 24.10 | A critical wound skips the save and deals mortal wounds equal to D. Mortal wounds come after the weapon's normal damage, and each critical wound damages at most one model, with the rest lost. "The same attacks" is read as that weapon's attacks, as weapons are resolved one after another. |
| Anti-KEYWORD X+ | 24.03 | Against the keyword, an unmodified wound roll of X+ is a critical wound, and so always wounds. |
| Twin-linked | 24.38 | Re-roll the wound roll. The app re-rolls failures only, not successful non-critical wounds when fishing for a critical. |
| Rapid Fire X | 24.30 | Within half range, X extra attack dice per model (X can be dice, e.g. D3). Ranged weapons only. |
| Blast / Blast X | 24.05 | X extra attack dice (1 for plain Blast) per 5 models in the target unit, rounded down, at the chosen size. |
| Cleave X | 24.06 | As Blast, when all the weapon's attacks target one unit, which they always do here. |
| Melta X | 24.25 | Within half range, add X to D. Devastating Wounds' mortal wounds use the increased D. |
| Heavy | 24.16 | +1 to hit for ranged attacks if the unit remained stationary (unengaged, not set up this turn, no model moved over 3"). |
| Lance | 24.21 | +1 to wound if the unit charged this turn. |
| Psychic | 24.29 | Ignores cover's BS penalty (see Benefit of Cover above). |

**No effect on one round of attacks:** Assault, Pistol, Close-Quarters, One
Shot and Extra Attacks only decide which weapons can be used. Torrent and
Ignores Cover are covered above.

**Not modelled** (shown struck through on the result):

- **Precision** (24.28): attacks could go to a visible Character first.
  Attacks always go to the rank and file first here.
- **Hazardous** (24.15): damage to the attacker's own unit afterwards.
- **Indirect Fire** (24.19, 10.07): the target always has cover, and
  unmodified hit rolls of 1-5 (or 1-3) fail.
- **Conversion**: not in the 11th edition Core Rules read; it's in 9
  datasheets.
- Faction- or datasheet-specific abilities in the data (e.g. C'tan Power,
  Plasma Warhead) are ignored.

**Not yet checked:** "half range" isn't defined on the pages read; the user
decides it. The critical hit and wound numbers (above).
