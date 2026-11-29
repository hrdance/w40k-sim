import { useMemo, useState } from 'react'
import { useFactions, useHealth, useUnits } from '../../api/hooks'

interface Props {
  title: string
  side: 'attacker' | 'defender'
  selectedId: string | null
  onSelect: (id: string) => void
}

const DEFAULT_FACTION = 'SM' // Space Marines

/** Sidebar panel: pick a faction, search its units, choose one. */
export function UnitPicker({ title, side, selectedId, onSelect }: Props) {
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
        {!ready && <li className="picker-empty">Waiting for unit data…</li>}
        {units.isPending && factionId && <li className="picker-empty">Loading units…</li>}
        {units.isError && <li className="picker-empty error">{units.error.message}</li>}
        {units.data && filtered.length === 0 && <li className="picker-empty">No units match “{query}”</li>}
        {filtered.map((u) => (
          <li key={u.id}>
            <button
              type="button"
              className={u.id === selectedId ? 'picker-item selected' : 'picker-item'}
              aria-pressed={u.id === selectedId}
              onClick={() => onSelect(u.id)}
            >
              <span className="picker-item-name">{u.name}</span>
              {u.role && <span className="picker-item-role">{u.role}</span>}
            </button>
          </li>
        ))}
      </ul>
    </section>
  )
}
