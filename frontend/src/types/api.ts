// Mirrors the Pydantic schemas in backend/src/w40k/api/schemas.py.
// Later these can be generated from the API's OpenAPI spec.

export interface Weapon {
  name: string
  range: number
  attacks: number
  skill: number
  strength: number
  ap: number
  damage: number
}

export interface Model {
  name: string
  movement: number
  toughness: number
  save: number
  wounds: number
  leadership: number
  obj_control: number
  base_size: number
  inv_save: number | null
}

export interface Presets {
  weapons: Weapon[]
  models: Model[]
}

export interface ExpectedDamageResult {
  expected_damage: number
  hit_on: number
  wound_on: number
  save_on: number | null
  p_hit: number
  p_wound: number
  p_fail_save: number
}
