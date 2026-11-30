import { num, pct, roll } from '../../format'
import type { SimulateResponse } from '../../types/api'

interface Props {
  result: SimulateResponse
  /** Total wounds in the defending unit at its chosen size */
  defenderWounds: number | null
}

export function ResultsPanel({ result, defenderWounds }: Props) {
  return (
    <section className="card results" aria-live="polite">
      <div className="results-headline">
        <div>
          <div className="results-value">{num(result.total_expected_damage)}</div>
          <div className="results-label">
            expected damage{defenderWounds !== null && ` of ${defenderWounds} wounds`}
          </div>
        </div>
        <p className="results-summary">
          <strong>{result.attacker}</strong> against <strong>{result.defender}</strong>, using the{' '}
          <strong>{result.target_model}</strong> profile as the target.
        </p>
      </div>

      <div className="table-scroll">
        <table className="stat-table results-table">
          <thead>
            <tr>
              <th className="col-name">Weapon</th>
              <th>Models</th>
              <th>Attacks</th>
              <th>Hit</th>
              <th>Wound</th>
              <th>Save</th>
              <th>Damage</th>
              <th>Expected</th>
            </tr>
          </thead>
          <tbody>
            {result.results.map((r) => (
              <tr key={r.weapon_id}>
                <td className="col-name">
                  {r.name}
                  {r.profile && <span className="weapon-profile"> – {r.profile}</span>}
                </td>
                <td>{r.count}</td>
                <td title={`average ${num(r.attacks_avg)}`}>{r.attacks}</td>
                <td>
                  {roll(r.hit_on, 'Auto')} <span className="muted">{pct(r.p_hit)}</span>
                </td>
                <td>
                  {roll(r.wound_on)} <span className="muted">{pct(r.p_wound)}</span>
                </td>
                <td>
                  {roll(r.save_on, 'None')} <span className="muted">{pct(1 - r.p_fail_save)}</span>
                </td>
                <td title={`average ${num(r.damage_avg)}`}>{r.damage}</td>
                <td className="col-total">{num(r.expected_damage)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <p className="footnote">
        Dice values use their averages. Weapon abilities such as Sustained Hits and Lethal Hits
        are not applied yet. Overkill and damage spilling between models are not modelled.
      </p>
    </section>
  )
}
