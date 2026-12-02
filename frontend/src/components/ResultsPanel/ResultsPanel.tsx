import { abilityLabel, num, pct, roll } from '../../format'
import type { SimulateResponse, WeaponResult } from '../../types/api'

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

/** Marks a hit roll that's been worsened by the defender's cover. */
const CoverTag = () => (
  <span className="cover-tag" title="Benefit of Cover: BS worsened by 1">
    cover
  </span>
)

/** The weapon's abilities that changed the result, and any that would have
 *  but aren't modelled. */
function AbilityChips({ r }: { r: WeaponResult }) {
  if (r.abilities.length === 0 && r.not_modelled.length === 0) return null
  return (
    <span className="chips result-abilities">
      {r.abilities.map((a) => (
        <span key={a} className="chip chip-applied">
          {abilityLabel(a)}
        </span>
      ))}
      {r.not_modelled.map((a) => (
        <span key={a} className="chip chip-not-modelled" title="Not modelled: the result ignores this ability">
          {abilityLabel(a)}
        </span>
      ))}
    </span>
  )
}

/** A characteristic as written, with its average after abilities when
 *  that says something new: "D6 avg 3.5", "1 avg 2" (Rapid Fire), "2". */
function WithAverage({ written, average }: { written: string; average: number }) {
  const same = String(Number(written)) === written && Number(written) === average
  return (
    <>
      {written}
      {!same && <span className="muted"> avg {num(average)}</span>}
    </>
  )
}

/** Hit chance, with the critical hit chance when abilities use it. */
const hitTitle = (r: WeaponResult) =>
  r.p_critical_hit > 0 ? `critical hit ${pct(r.p_critical_hit)} · ${num(r.expected_hits)} hits on average` : undefined

const woundTitle = (r: WeaponResult) =>
  r.expected_mortal_wounds > 0
    ? `critical wound ${pct(r.p_critical_wound)} · ${num(r.expected_mortal_wounds)} mortal wound rolls on average`
    : `critical wound ${pct(r.p_critical_wound)}`

interface Props {
  result: SimulateResponse
  /** Stat tiles and expandable per-weapon rows instead of a wide table,
   *  for the phone layout's results sheet */
  compact?: boolean
  /** The result is for earlier inputs and a new one is loading */
  stale?: boolean
}

export function ResultsPanel({ result, compact, stale }: Props) {
  const overkill = result.total_expected_damage - result.expected_wounds_lost
  const makeup = result.defender_models.map((m) => `${m.count} ${m.name}`).join(', ')
  const chances = atLeast(result.destroyed_distribution)

  return (
    <section
      className={`card results${compact ? ' results-compact' : ''}${stale ? ' stale' : ''}`}
      aria-live="polite"
      aria-busy={stale}
    >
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

      {compact ? (
        <ul className="weapon-results">
          {result.results.map((r) => (
            <li key={r.weapon_id}>
              <details>
                <summary>
                  <span className="weapon-results-name">
                    {r.name}
                    {r.profile && <span className="weapon-profile"> – {r.profile}</span>}{' '}
                    <span className="muted">×{r.count}</span>
                    <AbilityChips r={r} />
                  </span>
                  <span className="weapon-results-total">
                    {num(r.expected_wounds_lost)} W · <strong>{num(r.expected_destroyed)}</strong> dead
                  </span>
                </summary>
                <dl className="weapon-results-grid">
                  <div>
                    <dt>Attacks</dt>
                    <dd>
                      <WithAverage written={r.attacks} average={r.attacks_avg} />
                    </dd>
                  </div>
                  <div>
                    <dt>Hit</dt>
                    <dd title={hitTitle(r)}>
                      {roll(r.hit_on, 'Auto')} <span className="muted">{pct(r.p_hit)}</span>
                      {r.in_cover && <CoverTag />}
                    </dd>
                  </div>
                  <div>
                    <dt>Wound</dt>
                    <dd title={woundTitle(r)}>
                      {roll(r.wound_on)} <span className="muted">{pct(r.p_wound)}</span>
                    </dd>
                  </div>
                  <div>
                    <dt>Save</dt>
                    <dd>
                      {roll(r.save_on, 'None')} <span className="muted">{pct(1 - r.p_fail_save)}</span>
                    </dd>
                  </div>
                  <div>
                    <dt>Damage</dt>
                    <dd>
                      <WithAverage written={r.damage} average={r.damage_avg} />
                    </dd>
                  </div>
                  <div>
                    <dt>Raw dmg</dt>
                    <dd>{num(r.expected_damage)}</dd>
                  </div>
                </dl>
              </details>
            </li>
          ))}
        </ul>
      ) : (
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
                    <AbilityChips r={r} />
                  </td>
                  <td>{r.count}</td>
                  <td>
                    <WithAverage written={r.attacks} average={r.attacks_avg} />
                  </td>
                  <td title={hitTitle(r)}>
                    {roll(r.hit_on, 'Auto')} <span className="muted">{pct(r.p_hit)}</span>
                    {r.in_cover && <CoverTag />}
                  </td>
                  <td title={woundTitle(r)}>
                    {roll(r.wound_on)} <span className="muted">{pct(r.p_wound)}</span>
                  </td>
                  <td>
                    {roll(r.save_on, 'None')} <span className="muted">{pct(1 - r.p_fail_save)}</span>
                  </td>
                  <td>
                    <WithAverage written={r.damage} average={r.damage_avg} />
                  </td>
                  <td className="muted">{num(r.expected_damage)}</td>
                  <td>{num(r.expected_wounds_lost)}</td>
                  <td className="col-total">{num(r.expected_destroyed)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      <p className="footnote">
        Weapons are resolved top to bottom, and damage carries over between them. Attacks go to the rank and
        file first and leaders last, always finishing off a damaged model before the next. Hit, wound and
        save are shown against the first model attacked. Cover worsens ranged weapons' BS by 1, to no
        worse than 6+, except for Torrent, Ignores Cover and Psychic weapons. Attacks and damage show their
        average per model where dice or abilities change it. Highlighted abilities are applied; struck-through ones
        (Precision, Hazardous, Indirect Fire) aren't modelled. Mortal wounds from Devastating Wounds come after
        each weapon's normal damage.
      </p>
    </section>
  )
}
