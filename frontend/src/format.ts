// Small display helpers shared by components.

export const roll = (n: number | null, none = '–') => (n === null ? none : `${n}+`)
export const pct = (p: number) => `${(p * 100).toFixed(0)}%`
export const num = (n: number, digits = 2) => n.toFixed(digits).replace(/\.?0+$/, '')
export const ap = (n: number) => (n === 0 ? '0' : String(n))
export const orDash = (n: number | null | undefined, suffix = '') =>
  n === null || n === undefined ? '–' : `${n}${suffix}`

/** A weapon ability as the datasheets write it, in one consistent case:
 *  "SUSTAINED HITS d3" -> "Sustained Hits D3", "LETHAL HITS: non-MONSTER/VEHICLE"
 *  -> "Lethal Hits: non-Monster/Vehicle". */
export const abilityLabel = (raw: string) =>
  raw
    .toLowerCase()
    .replace(/(^|[\s/:-])([a-z])/g, (_, sep: string, c: string) => sep + c.toUpperCase())
    .replace(/(^|[\s/:])Non-/g, '$1non-')
