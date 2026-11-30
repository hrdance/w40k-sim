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

// On AWS, CloudFront signs each request it forwards to the API's Lambda
// function, and for requests with a body it needs the body's SHA-256 hash
// in this header. It does no harm elsewhere (the Vite proxy ignores it).
async function sha256Hex(text: string): Promise<string> {
  const digest = await crypto.subtle.digest('SHA-256', new TextEncoder().encode(text))
  return Array.from(new Uint8Array(digest), (b) => b.toString(16).padStart(2, '0')).join('')
}

async function postJson<T>(path: string, data: unknown): Promise<T> {
  const body = JSON.stringify(data)
  return request<T>(path, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      'x-amz-content-sha256': await sha256Hex(body),
    },
    body,
  })
}

export const api = {
  health: () => request<Health>('/api/health'),
  factions: () => request<Faction[]>('/api/factions'),
  units: (factionId: string) =>
    request<UnitSummary[]>(`/api/units?faction_id=${encodeURIComponent(factionId)}`),
  unit: (id: string) => request<UnitDetail>(`/api/units/${encodeURIComponent(id)}`),
  simulate: (body: SimulateRequest) => postJson<SimulateResponse>('/api/simulate', body),
}
