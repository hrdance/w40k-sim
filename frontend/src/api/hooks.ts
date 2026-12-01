// TanStack Query hooks: each one fetches, caches and tracks loading/error
// state for one kind of API data, so components don't manage that themselves.

import { keepPreviousData, useQuery } from '@tanstack/react-query'
import type { SimulateRequest } from '../types/api'
import { api } from './client'

// Unit data only changes when the backend imports a new export, so cached
// results can be reused for a while without refetching.
const FIVE_MINUTES = 5 * 60 * 1000

export function useHealth() {
  return useQuery({
    queryKey: ['health'],
    queryFn: api.health,
    // Poll while the backend is still building its first database.
    refetchInterval: (query) => (query.state.data?.status === 'ok' ? false : 3000),
  })
}

export function useFactions(enabled = true) {
  return useQuery({ queryKey: ['factions'], queryFn: api.factions, staleTime: FIVE_MINUTES, enabled })
}

export function useUnits(factionId: string | null) {
  return useQuery({
    queryKey: ['units', factionId],
    queryFn: () => api.units(factionId!),
    enabled: factionId !== null,
    staleTime: FIVE_MINUTES,
  })
}

export function useUnit(id: string | null) {
  return useQuery({
    queryKey: ['unit', id],
    queryFn: () => api.unit(id!),
    enabled: id !== null,
    staleTime: FIVE_MINUTES,
  })
}

/** Runs a simulation whenever the request changes; null means the inputs
 *  aren't complete yet. While a new result loads, the last one stays in
 *  `data` (with `isPlaceholderData` set) so the results don't flicker. */
export function useSimulation(request: SimulateRequest | null) {
  return useQuery({
    queryKey: ['simulate', request],
    queryFn: () => api.simulate(request!),
    enabled: request !== null,
    placeholderData: keepPreviousData,
    staleTime: FIVE_MINUTES,
    retry: 1,
  })
}
