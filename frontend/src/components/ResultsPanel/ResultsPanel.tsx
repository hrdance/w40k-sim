import { num, pct, roll } from '../../format'
import type { SimulateResponse } from '../../types/api'

/** Chance of destroying at least k models, for k = 1 up to the last one
 *  with a meaningful chance (at least 0.5%). */
function atLeast(distribution: number[]): { k: number; p: number }[] {
  const out: { k: number; p: number }[] = []
  let tail = 0
  for (let k = distribution.length - 1; k >= 1; k--) {
    tail += distribution[k]
    out.unshift({ k, p: tail })
  }
  return out.filter((x) => x.p >= 0.005)
}

export function ResultsPanel({ result }: { result: SimulateResponse }) {
  const overkill = result.total_expected_damage - result.expected_wounds_lost
  const makeup = result.defender_models.map((m) => `${m.count} ${m.name}`).join(', ')
  const chances = atLeast(result.destroyed_distribution)

  return (
    <section className="card results" aria-live="polite">
      <div className="results-headline">
        <div>
          <div className="results-value">{num(result.expected_destroyed)}</div>
          <div className="results-label">of {result.defender_size} models destroyed</div>
        </div>
        <div>
          <div className="results-value results-value-small">{num(result.expected_wounds_lost)}</div>
          <div className="results-label">of {result.defender_wounds} wounds lost</div>
        </div>
        <div>
          <div className="results-value results-value-small">{pct(result.p_wiped)}</div>
          <div className="results-label">chance to wipe the unit</div>
        </div>
        <p className="results-summary">
          <strong>{result.attacker}</strong> against <strong>{result.defender}</strong> ({makeup}).{' '}
          {num(result.total_expected_damage)} damage on average
          {overkill >= 0.005 && <>, of which {num(overkill)} is lost to overkill</>}.
        </p>
      </div>

      {chances.length > 0 && (
        <div className="kill-chances">
          <span className="muted">Chance to destroy at least</span>
          {chances.map(({ k, p }) => (
            <span key={k} className="chip">
              {k}: {pct(p)}
            </span>
          ))}
        </div>
      )}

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
              <th title="Average damage, counting damage lost to overkill">Raw dmg</th>
              <th title="Wounds actually removed, overkill excluded">Wounds lost</th>
              <th>Destroyed</th>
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
                <td className="muted">{num(r.expected_damage)}</td>
                <td>{num(r.expected_wounds_lost)}</td>
                <td className="col-total">{num(r.expected_destroyed)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <p className="footnote">
        Weapons are resolved top to bottom, and damage carries over between them. Attacks go to the rank and
        file first and leaders last, always finishing off a damaged model before the next. Hit, wound and
        save are shown against the first model attacked. Weapon abilities such as Sustained Hits and Lethal
        Hits are not applied yet.
      </p>
    </section>
  )
}
