// The units picked most recently, on either side, kept in this browser's
// localStorage so they survive a reload. Losing them is harmless.

import { useCallback, useState } from 'react'
import type { UnitSummary } from '../types/api'

const KEY = 'w40k-sim:recent-units'
const MAX = 6

function isUnitSummary(v: unknown): v is UnitSummary {
  const u = v as UnitSummary
  return typeof u?.id === 'string' && typeof u.name === 'string' && typeof u.faction_id === 'string'
}

function load(): UnitSummary[] {
  try {
    const parsed: unknown = JSON.parse(localStorage.getItem(KEY) ?? '[]')
    return Array.isArray(parsed) ? parsed.filter(isUnitSummary).slice(0, MAX) : []
  } catch {
    return []
  }
}

export function useRecentUnits() {
  const [recent, setRecent] = useState(load)
  const remember = useCallback((unit: UnitSummary) => {
    setRecent((prev) => {
      const next = [unit, ...prev.filter((u) => u.id !== unit.id)].slice(0, MAX)
      try {
        localStorage.setItem(KEY, JSON.stringify(next))
      } catch {
        // Storage can be full or blocked (private browsing); keep it in memory.
      }
      return next
    })
  }, [])
  return { recent, remember }
}
