// Mirrors the Pydantic schemas in backend/src/w40k/api/.
// Later these can be generated from the API's OpenAPI spec (/openapi.json).

export interface Health {
  status: 'ok' | 'loading'
  data: { source_stamp: string; imported_at: string; unit_count: number } | null
}

export interface Faction {
  id: string
  name: string
}

export interface UnitSummary {
  id: string
  name: string
  faction_id: string
  role: string | null
}

export interface ModelProfile {
  line: number
  name: string
  movement: number | null
  toughness: number
  save: number
  inv_save: number | null
  inv_save_note: string | null
  wounds: number
  leadership: number | null
  obj_control: number | null
  base_size: string | null
}

export interface WeaponKeyword {
  name: string
  value: string | null
  target: string | null
  condition: string | null
  raw: string
}

export interface WeaponProfile {
  id: number
  group_line: number
  name: string
  profile: string | null
  type: 'ranged' | 'melee'
  range: number | null
  attacks: string
  skill: number | null // null = Torrent, always hits
  strength: number
  ap: number
  damage: string
  keywords: WeaponKeyword[]
}

export interface DefaultWargear {
  model_line: number | null // null = every model
  group_line: number | null // matches WeaponProfile.group_line; null = not matched
  count: number
  raw_name: string
}

export interface UnitDetail extends UnitSummary {
  link: string | null
  loadout: string | null
  models: ModelProfile[]
  weapons: WeaponProfile[]
  keywords: { keyword: string; is_faction_keyword: boolean }[]
  costs: { models: number; points: number }[]
  default_wargear: DefaultWargear[]
  /** Models of each profile per unit size; empty if it couldn't be read */
  composition: { size: number; model_line: number; count: number }[]
  /** Core abilities, e.g. Stealth. model is null when every model has it */
  abilities: { name: string; parameter: string | null; model: string | null }[]
}

export interface SimulateRequest {
  attacker_id: string
  defender_id: string
  defender_size: number | null
  /** Resolved in this order, as damage carries between weapons */
  weapons: { weapon_id: number; count: number }[]
  /** Defender has the benefit of cover: ranged attacks' BS is worsened by 1 */
  in_cover: boolean
  /** Defender is within half range: Rapid Fire adds attacks, Melta adds damage */
  half_range: boolean
  /** Attacker remained stationary: Heavy weapons get +1 to hit */
  stationary: boolean
  /** Attacker charged this turn: Lance weapons get +1 to wound */
  charged: boolean
}

export interface WeaponResult {
  weapon_id: number
  name: string
  profile: string | null
  count: number
  attacks: string
  damage: string
  attacks_avg: number // per model, after Rapid Fire, Blast and Cleave
  damage_avg: number // after Melta
  /** The defender's cover applied to this weapon; hit_on already includes it */
  in_cover: boolean
  hit_on: number | null
  wound_on: number
  save_on: number | null
  p_hit: number
  p_wound: number
  p_fail_save: number
  p_critical_hit: number
  p_critical_wound: number // after re-rolls
  expected_hits: number // Sustained Hits included
  expected_mortal_wounds: number // critical wounds from Devastating Wounds
  /** Abilities in effect against this target, as written on the datasheet */
  abilities: string[]
  /** Abilities that could matter but aren't modelled, e.g. Precision */
  not_modelled: string[]
  expected_damage: number // raw, overkill included
  expected_destroyed: number // models this weapon destroys, after the ones before it
  expected_wounds_lost: number // overkill excluded
}

export interface SimulateResponse {
  attacker: string
  defender: string
  defender_size: number
  /** In the order attacks are allocated */
  defender_models: { name: string; count: number; wounds: number }[]
  defender_wounds: number
  results: WeaponResult[]
  total_expected_damage: number // raw, overkill included
  expected_destroyed: number
  expected_wounds_lost: number
  p_wiped: number
  /** [k] = chance exactly k models are destroyed */
  destroyed_distribution: number[]
}
