// Small display helpers shared by components.

export const roll = (n: number | null, none = '–') => (n === null ? none : `${n}+`)
export const pct = (p: number) => `${(p * 100).toFixed(0)}%`
export const num = (n: number, digits = 2) => n.toFixed(digits).replace(/\.?0+$/, '')
export const ap = (n: number) => (n === 0 ? '0' : String(n))
export const orDash = (n: number | null | undefined, suffix = '') =>
  n === null || n === undefined ? '–' : `${n}${suffix}`
