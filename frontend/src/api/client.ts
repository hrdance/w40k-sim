import type {
  Faction,
  Health,
  SimulateRequest,
  SimulateResponse,
  UnitDetail,
  UnitSummary,
} from '../types/api'

export class ApiError extends Error {
  status: number
  constructor(status: number, message: string) {
    super(message)
    this.status = status
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const resp = await fetch(path, init)
  if (!resp.ok) {
    // FastAPI puts error messages in {"detail": ...}
    const body = await resp.json().catch(() => null)
    const detail = typeof body?.detail === 'string' ? body.detail : resp.statusText
    throw new ApiError(resp.status, detail)
  }
  return resp.json() as Promise<T>
}

export const api = {
  health: () => request<Health>('/api/health'),
  factions: () => request<Faction[]>('/api/factions'),
  units: (factionId: string) =>
    request<UnitSummary[]>(`/api/units?faction_id=${encodeURIComponent(factionId)}`),
  unit: (id: string) => request<UnitDetail>(`/api/units/${encodeURIComponent(id)}`),
  simulate: (body: SimulateRequest) =>
    request<SimulateResponse>('/api/simulate', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(body),
    }),
}
