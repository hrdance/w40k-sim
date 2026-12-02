import { useMemo, useState } from 'react'
import { useFactions, useHealth, useUnits } from '../../api/hooks'
import type { UnitSummary } from '../../types/api'

interface Props {
  title: string
  side: 'attacker' | 'defender'
  selectedId: string | null
  onSelect: (unit: UnitSummary) => void
  /** Recently picked units (any faction), listed above the search results
   *  while the search box is empty. */
  recent?: UnitSummary[]
}

const DEFAULT_FACTION = 'SM' // Space Marines

/** Pick a faction, search its units, choose one. Used in the desktop
 *  unit cards and in the phone layout's full-screen picker. */
export function UnitPicker({ title, side, selectedId, onSelect, recent }: Props) {
  const ready = useHealth().data?.status === 'ok'
  const factions = useFactions(ready)
  const [chosenFaction, setChosenFaction] = useState<string | null>(null)
  const [query, setQuery] = useState('')

  // Until the user picks one, default to Space Marines (or the first faction).
  const factionId =
    chosenFaction ??
    (factions.data?.some((f) => f.id === DEFAULT_FACTION) ? DEFAULT_FACTION : factions.data?.[0]?.id) ??
    null
  const units = useUnits(factionId)

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase()
    return (units.data ?? []).filter((u) => !q || u.name.toLowerCase().includes(q))
  }, [units.data, query])

  return (
    <section className={`picker picker-${side}`} aria-label={`${title} unit`}>
      <h2 className="picker-title">{title}</h2>

      <div className="picker-controls">
        <select
          aria-label={`${title} faction`}
          value={factionId ?? ''}
          disabled={!factions.data}
          onChange={(e) => {
            setChosenFaction(e.target.value)
            setQuery('')
          }}
        >
          {!factions.data && <option>Loading factions…</option>}
          {factions.data?.map((f) => (
            <option key={f.id} value={f.id}>
              {f.name}
            </option>
          ))}
        </select>
        <input
          type="search"
          placeholder="Search units"
          aria-label={`Search ${title.toLowerCase()} units`}
          value={query}
          onChange={(e) => setQuery(e.target.value)}
        />
      </div>

      <ul className="picker-list">
        {recent && recent.length > 0 && !query.trim() && (
          <>
            <li className="picker-section">Recent</li>
            {recent.map((u) => (
              <li key={`recent-${u.id}`}>
                <PickerItem unit={u} selected={u.id === selectedId} onSelect={onSelect} />
              </li>
            ))}
            <li className="picker-section">{factions.data?.find((f) => f.id === factionId)?.name ?? 'Units'}</li>
          </>
        )}
        {!ready && <li className="picker-empty">Waiting for unit data…</li>}
        {units.isPending && factionId && <li className="picker-empty">Loading units…</li>}
        {units.isError && <li className="picker-empty error">{units.error.message}</li>}
        {units.data && filtered.length === 0 && <li className="picker-empty">No units match “{query}”</li>}
        {filtered.map((u) => (
          <li key={u.id}>
            <PickerItem unit={u} selected={u.id === selectedId} onSelect={onSelect} />
          </li>
        ))}
      </ul>
    </section>
  )
}

function PickerItem({ unit, selected, onSelect }: { unit: UnitSummary; selected: boolean; onSelect: (u: UnitSummary) => void }) {
  return (
    <button
      type="button"
      className={selected ? 'picker-item selected' : 'picker-item'}
      aria-pressed={selected}
      onClick={() => onSelect(unit)}
    >
      <span className="picker-item-name">{unit.name}</span>
      {unit.role && <span className="picker-item-role">{unit.role}</span>}
    </button>
  )
}
