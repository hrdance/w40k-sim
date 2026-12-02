// Unit composition estimates, and turning a unit's default loadout into a
// starting weapon selection.

import type { Phase } from './components/Header'
import type { ModelProfile, UnitDetail, WeaponProfile } from './types/api'
import type { WeaponSelection } from './components/WargearSelector/WargearSelector'

// Pistols are tagged "Pistol" in 10th edition data, "Close-quarters" in 11th.
const PISTOL_KEYWORDS = new Set(['pistol', 'close-quarters'])
const isPistol = (w: WeaponProfile) => w.keywords.some((k) => PISTOL_KEYWORDS.has(k.name))

/** The rank-and-file profile: fewest wounds, and on a tie the later line
 *  (leaders like Sergeants and Nobs usually come first or have more wounds).
 *  Matches the backend's default target. */
export function rankAndFile(models: ModelProfile[]): ModelProfile | undefined {
  return models.reduce<ModelProfile | undefined>(
    (best, m) => (!best || m.wounds < best.wounds || (m.wounds === best.wounds && m.line > best.line) ? m : best),
    undefined,
  )
}

/** Whether every model in the unit has this core ability, e.g. Stealth. */
export const hasAbility = (unit: UnitDetail, name: string) =>
  unit.abilities.some((a) => a.model === null && a.name.toLowerCase() === name.toLowerCase())

/** The unit sizes it can be taken at, smallest first. */
export function unitSizes(unit: UnitDetail): number[] {
  const sizes = unit.costs.map((c) => c.models)
  return sizes.length > 0 ? sizes : [unit.models.length || 1]
}

/** How many of each model profile a unit of this size has, from the
 *  datasheet's unit composition. Where that couldn't be read, assume one of
 *  each named model (Sergeant, Nob...) and the rest are rank and file. */
export function modelCounts(unit: UnitDetail, size: number): Map<number, number> {
  const counts = new Map<number, number>()
  const known = unit.composition.filter((c) => c.size === size)
  if (known.length > 0) {
    for (const m of unit.models) counts.set(m.line, 0)
    for (const c of known) counts.set(c.model_line, c.count)
    return counts
  }
  for (const m of unit.models) counts.set(m.line, 1)
  const rank = rankAndFile(unit.models)
  if (rank) counts.set(rank.line, Math.max(1, size - (unit.models.length - 1)))
  return counts
}

/** Total wounds across a unit of this size. */
export function totalWounds(unit: UnitDetail, size: number): number {
  const counts = modelCounts(unit, size)
  return unit.models.reduce((sum, m) => sum + m.wounds * (counts.get(m.line) ?? 0), 0)
}

/** The weapons a unit of this size carries by default in this phase, with how
 *  many models use each. Multi-profile weapons start on their first profile.
 *  In shooting, a model with any other ranged weapon doesn't also count its
 *  pistols. */
export function defaultSelection(unit: UnitDetail, phase: Phase, size: number): WeaponSelection {
  const type = phase === 'shooting' ? 'ranged' : 'melee'
  const firstProfile = new Map<number, WeaponProfile>()
  for (const w of unit.weapons) {
    if (w.type === type && !firstProfile.has(w.group_line)) firstProfile.set(w.group_line, w)
  }

  const counts = modelCounts(unit, size)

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
    if (models === 0) continue
    const hasOtherGun = phase === 'shooting' && items.some((i) => !isPistol(i.weapon))
    for (const { weapon, count } of items) {
      if (hasOtherGun && isPistol(weapon)) continue
      selection[weapon.id] = Math.min(100, (selection[weapon.id] ?? 0) + models * count)
    }
  }
  return selection
}
