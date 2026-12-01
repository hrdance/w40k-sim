import { orDash, roll } from '../format'
import type { ModelProfile } from '../types/api'

interface Props {
  models: ModelProfile[]
  /** How many of each profile (by line) the unit has at its chosen size */
  counts?: Map<number, number>
  /** One line per model instead of a table, for narrow screens */
  compact?: boolean
}

/** A unit's model profiles: how many, M, T, Sv, Inv, W, Ld, OC. */
export function ModelTable({ models, counts, compact }: Props) {
  if (compact)
    return (
      <ul className="model-list">
        {models.map((m) => (
          <li key={m.line}>
            <span className="model-name">
              {counts && <span className="muted">{counts.get(m.line) ?? '–'}× </span>}
              {m.name}
            </span>
            <span className="model-stats">
              M{orDash(m.movement, '"')} T{m.toughness} Sv{roll(m.save)}
              {m.inv_save !== null && (
                <span title={m.inv_save_note ?? undefined}>
                  {' '}
                  Inv{roll(m.inv_save)}
                  {m.inv_save_note && '*'}
                </span>
              )}{' '}
              W{m.wounds} Ld{roll(m.leadership)} OC{orDash(m.obj_control)}
            </span>
          </li>
        ))}
      </ul>
    )
  return (
    <div className="table-scroll">
      <table className="stat-table">
        <thead>
          <tr>
            {counts && <th className="col-count">No.</th>}
            <th className="col-name">Model</th>
            <th>M</th>
            <th>T</th>
            <th>Sv</th>
            <th>Inv</th>
            <th>W</th>
            <th>Ld</th>
            <th>OC</th>
          </tr>
        </thead>
        <tbody>
          {models.map((m) => (
            <tr key={m.line}>
              {counts && <td className="col-count">{counts.get(m.line) ?? '–'}</td>}
              <td className="col-name">{m.name}</td>
              <td>{orDash(m.movement, '"')}</td>
              <td>{m.toughness}</td>
              <td>{roll(m.save)}</td>
              <td title={m.inv_save_note ?? undefined}>
                {roll(m.inv_save)}
                {m.inv_save_note && '*'}
              </td>
              <td>{m.wounds}</td>
              <td>{roll(m.leadership)}</td>
              <td>{orDash(m.obj_control)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}
