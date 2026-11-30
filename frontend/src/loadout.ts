// Turns a unit's default loadout into a starting weapon selection.

import type { Phase } from './components/Header'
import type { UnitDetail, WeaponProfile } from './types/api'
import type { WeaponSelection } from './components/WargearSelector/WargearSelector'

// Pistols are tagged "Pistol" in 10th edition data, "Close-quarters" in 11th.
const PISTOL_KEYWORDS = new Set(['pistol', 'close-quarters'])
const isPistol = (w: WeaponProfile) => w.keywords.some((k) => PISTOL_KEYWORDS.has(k.name))

/** How many of each model profile the smallest unit has. The API doesn't give
 *  unit composition, so assume one of each named model (Sergeant, Nob...) and
 *  the rest are rank and file: the profile with the fewest wounds, later line
 *  on a tie. */
function modelCounts(unit: UnitDetail): Map<number, number> {
  const size = unit.costs[0]?.models ?? unit.models.length
  const rankAndFile = unit.models.reduce<UnitDetail['models'][number] | undefined>(
    (best, m) => (!best || m.wounds < best.wounds || (m.wounds === best.wounds && m.line > best.line) ? m : best),
    undefined,
  )
  const counts = new Map<number, number>()
  for (const m of unit.models) counts.set(m.line, 1)
  if (rankAndFile) counts.set(rankAndFile.line, Math.max(1, size - (unit.models.length - 1)))
  return counts
}

/** The weapons the unit's smallest size carries by default in this phase, with
 *  how many models use each. Multi-profile weapons start on their first
 *  profile. In shooting, a model with any other ranged weapon doesn't also
 *  count its pistols. */
export function defaultSelection(unit: UnitDetail, phase: Phase): WeaponSelection {
  const type = phase === 'shooting' ? 'ranged' : 'melee'
  const firstProfile = new Map<number, WeaponProfile>()
  for (const w of unit.weapons) {
    if (w.type === type && !firstProfile.has(w.group_line)) firstProfile.set(w.group_line, w)
  }

  const counts = modelCounts(unit)
  const size = unit.costs[0]?.models ?? unit.models.length

  // Group by who carries it: null = every model, else one model profile.
  const byCarrier = new Map<number | null, { weapon: WeaponProfile; count: number }[]>()
  for (const item of unit.default_wargear) {
    const weapon = item.group_line === null ? undefined : firstProfile.get(item.group_line)
    if (!weapon) continue
    const list = byCarrier.get(item.model_line) ?? []
    list.push({ weapon, count: item.count })
    byCarrier.set(item.model_line, list)
  }

  const selection: WeaponSelection = {}
  for (const [line, items] of byCarrier) {
    const models = line === null ? size : (counts.get(line) ?? 1)
    const hasOtherGun = phase === 'shooting' && items.some((i) => !isPistol(i.weapon))
    for (const { weapon, count } of items) {
      if (hasOtherGun && isPistol(weapon)) continue
      selection[weapon.id] = Math.min(100, (selection[weapon.id] ?? 0) + models * count)
    }
  }
  return selection
}
