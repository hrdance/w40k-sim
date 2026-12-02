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
