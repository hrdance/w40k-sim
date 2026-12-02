import { abilityLabel, ap, roll } from '../../format'
import type { WeaponProfile } from '../../types/api'
import type { Phase } from '../Header'

/** weapon id -> number of models firing it */
export type WeaponSelection = Record<number, number>

interface Props {
  weapons: WeaponProfile[]
  phase: Phase
  selection: WeaponSelection
  onChange: (next: WeaponSelection) => void
  /** A list with large tap targets and +/− steppers instead of a table,
   *  for narrow screens */
  compact?: boolean
}

/** The attacker's weapons for the current phase (ranged for shooting, melee
 *  for melee), with a checkbox and "models firing" count for each profile. */
export function WargearSelector({ weapons, phase, selection, onChange, compact }: Props) {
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

  if (compact)
    return (
      <>
        {sections.map((section) => (
          <ul key={section.title} className="weapon-list" aria-label={section.title}>
            {section.items.map((w) => {
              const checked = selection[w.id] !== undefined
              return (
                <li key={w.id} className={checked ? 'selected' : undefined}>
                  <label className="weapon-pick">
                    <input type="checkbox" checked={checked} onChange={() => toggle(w.id)} />
                    <span>
                      <span className="weapon-name">
                        {w.name}
                        {w.profile && <span className="weapon-profile"> – {w.profile}</span>}
                      </span>
                      <span className="weapon-stats">{weaponStats(w)}</span>
                      {w.keywords.length > 0 && (
                        <span className="chips">
                          {w.keywords.map((k) => (
                            <span key={k.raw} className="chip">
                              {abilityLabel(k.raw)}
                            </span>
                          ))}
                        </span>
                      )}
                    </span>
                  </label>
                  {checked && (
                    <Stepper
                      value={selection[w.id]}
                      onChange={(n) => setCount(w.id, n)}
                      label={`Models firing ${w.name}`}
                    />
                  )}
                </li>
              )
            })}
          </ul>
        ))}
      </>
    )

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
                            {abilityLabel(k.raw)}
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

/** A weapon's profile on one line, such as 24" · A2 · BS3+ · S4 · AP-1 · D1 */
function weaponStats(w: WeaponProfile): string {
  const skill = w.skill === null ? 'Torrent' : `${w.type === 'melee' ? 'WS' : 'BS'}${w.skill}+`
  return [w.range === null ? 'Melee' : `${w.range}"`, `A${w.attacks}`, skill, `S${w.strength}`, `AP${ap(w.ap)}`, `D${w.damage}`].join(' · ')
}

function Stepper({ value, onChange, label }: { value: number; onChange: (n: number) => void; label: string }) {
  return (
    <span className="stepper" role="group" aria-label={label}>
      <button type="button" aria-label="Fewer" onClick={() => onChange(value - 1)} disabled={value <= 1}>
        −
      </button>
      <span aria-live="polite">{value}</span>
      <button type="button" aria-label="More" onClick={() => onChange(value + 1)} disabled={value >= 100}>
        +
      </button>
    </span>
  )
}
