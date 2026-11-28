import type { ExpectedDamageResult, Model, Presets, Weapon } from '../types/api'

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const resp = await fetch(path, init)
  if (!resp.ok) {
    throw new Error(`${resp.status} ${resp.statusText}: ${await resp.text()}`)
  }
  return resp.json() as Promise<T>
}

export function getPresets(): Promise<Presets> {
  return request('/api/presets')
}

export function getExpectedDamage(weapon: Weapon, target: Model): Promise<ExpectedDamageResult> {
  return request('/api/expected-damage', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ weapon, target }),
  })
}
