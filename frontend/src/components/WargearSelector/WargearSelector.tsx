import { ap, roll } from '../../format'
import type { WeaponProfile } from '../../types/api'
import type { Phase } from '../Header'

/** weapon id -> number of models firing it */
export type WeaponSelection = Record<number, number>

interface Props {
  weapons: WeaponProfile[]
  phase: Phase
  selection: WeaponSelection
  onChange: (next: WeaponSelection) => void
}

/** The attacker's weapons for the current phase (ranged for shooting, melee
 *  for melee), with a checkbox and "models firing" count for each profile. */
export function WargearSelector({ weapons, phase, selection, onChange }: Props) {
  const toggle = (id: number) => {
    const next = { ...selection }
    if (next[id]) delete next[id]
    else next[id] = 1
    onChange(next)
  }
  const setCount = (id: number, count: number) =>
    onChange({ ...selection, [id]: Math.max(1, Math.min(100, count || 1)) })

  const sections = [
    phase === 'shooting'
      ? { title: 'Ranged weapons', items: weapons.filter((w) => w.type === 'ranged') }
      : { title: 'Melee weapons', items: weapons.filter((w) => w.type === 'melee') },
  ].filter((s) => s.items.length > 0)

  if (sections.length === 0)
    return <p className="muted">This unit has no {phase === 'shooting' ? 'ranged' : 'melee'} weapons.</p>

  return (
    <div className="table-scroll">
      <table className="stat-table weapon-table">
        {sections.map((section) => (
          <tbody key={section.title}>
            <tr className="section-row">
              <th colSpan={3} className="col-name">{section.title}</th>
              <th>Range</th>
              <th>A</th>
              <th>{section.items[0].type === 'melee' ? 'WS' : 'BS'}</th>
              <th>S</th>
              <th>AP</th>
              <th>D</th>
            </tr>
            {section.items.map((w) => {
              const checked = selection[w.id] !== undefined
              return (
                <tr key={w.id} className={checked ? 'row-selected' : undefined}>
                  <td>
                    <input
                      type="checkbox"
                      checked={checked}
                      onChange={() => toggle(w.id)}
                      aria-label={`Use ${w.name}${w.profile ? ` (${w.profile})` : ''}`}
                    />
                  </td>
                  <td className="col-name">
                    <span className="weapon-name">
                      {w.name}
                      {w.profile && <span className="weapon-profile"> – {w.profile}</span>}
                    </span>
                    {w.keywords.length > 0 && (
                      <span className="chips">
                        {w.keywords.map((k) => (
                          <span key={k.raw} className="chip">
                            {k.raw}
                          </span>
                        ))}
                      </span>
                    )}
                  </td>
                  <td className="col-count">
                    {checked && (
                      <label className="count">
                        <span>×</span>
                        <input
                          type="number"
                          min={1}
                          max={100}
                          value={selection[w.id]}
                          aria-label={`Models firing ${w.name}`}
                          onChange={(e) => setCount(w.id, Number(e.target.value))}
                        />
                      </label>
                    )}
                  </td>
                  <td>{w.range === null ? 'Melee' : `${w.range}"`}</td>
                  <td>{w.attacks}</td>
                  <td>{roll(w.skill, 'Auto')}</td>
                  <td>{w.strength}</td>
                  <td>{ap(w.ap)}</td>
                  <td>{w.damage}</td>
                </tr>
              )
            })}
          </tbody>
        ))}
      </table>
    </div>
  )
}
