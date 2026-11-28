import { useEffect, useState } from 'react'
import { getExpectedDamage, getPresets } from './api/client'
import type { ExpectedDamageResult, Model, Weapon } from './types/api'

type NumericKeys<T> = { [K in keyof T]: T[K] extends number | null ? K : never }[keyof T]

interface StatProps<T> {
  label: string
  field: NumericKeys<T>
  value: T
  onChange: (next: T) => void
  optional?: boolean
}

// One labelled number input bound to a field of a weapon or model.
function Stat<T>({ label, field, value, onChange, optional }: StatProps<T>) {
  const current = value[field] as number | null
  return (
    <label className="stat">
      <span>{label}</span>
      <input
        type="number"
        value={current ?? ''}
        placeholder={optional ? '–' : undefined}
        onChange={(e) => {
          const raw = e.target.value
          const parsed = raw === '' ? (optional ? null : 0) : Number(raw)
          onChange({ ...value, [field]: parsed })
        }}
      />
    </label>
  )
}

const pct = (p: number) => `${(p * 100).toFixed(1)}%`
const roll = (n: number | null) => (n === null ? 'none' : `${n}+`)

export default function App() {
  const [weapon, setWeapon] = useState<Weapon | null>(null)
  const [target, setTarget] = useState<Model | null>(null)
  const [result, setResult] = useState<ExpectedDamageResult | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [loading, setLoading] = useState(false)

  useEffect(() => {
    getPresets()
      .then((p) => {
        setWeapon(p.weapons[0])
        setTarget(p.models[0])
      })
      .catch((e: Error) => setError(`Couldn't reach the API. Is the backend running? (${e.message})`))
  }, [])

  async function calculate() {
    if (!weapon || !target) return
    setLoading(true)
    setError(null)
    try {
      setResult(await getExpectedDamage(weapon, target))
    } catch (e) {
      setResult(null)
      setError((e as Error).message)
    } finally {
      setLoading(false)
    }
  }

  return (
    <main>
      <h1>w40k-sim</h1>
      <p className="subtitle">Expected damage from one weapon against one model.</p>

      {error && <p className="error">{error}</p>}

      {weapon && target && (
        <>
          <div className="panels">
            <section className="panel">
              <h2>Attacker: {weapon.name}</h2>
              <div className="stats">
                <Stat label="Attacks" field="attacks" value={weapon} onChange={setWeapon} />
                <Stat label="BS/WS" field="skill" value={weapon} onChange={setWeapon} />
                <Stat label="Strength" field="strength" value={weapon} onChange={setWeapon} />
                <Stat label="AP" field="ap" value={weapon} onChange={setWeapon} />
                <Stat label="Damage" field="damage" value={weapon} onChange={setWeapon} />
              </div>
            </section>

            <section className="panel">
              <h2>Target: {target.name}</h2>
              <div className="stats">
                <Stat label="Toughness" field="toughness" value={target} onChange={setTarget} />
                <Stat label="Save" field="save" value={target} onChange={setTarget} />
                <Stat label="Invuln" field="inv_save" value={target} onChange={setTarget} optional />
                <Stat label="Wounds" field="wounds" value={target} onChange={setTarget} />
              </div>
            </section>
          </div>

          <button onClick={calculate} disabled={loading}>
            {loading ? 'Calculating…' : 'Calculate'}
          </button>
        </>
      )}

      {result && (
        <section className="result">
          <div className="headline">
            <span className="value">{result.expected_damage.toFixed(3)}</span>
            <span className="label">expected damage</span>
          </div>
          <table>
            <tbody>
              <tr><td>Hit</td><td>{roll(result.hit_on)}</td><td>{pct(result.p_hit)}</td></tr>
              <tr><td>Wound</td><td>{roll(result.wound_on)}</td><td>{pct(result.p_wound)}</td></tr>
              <tr><td>Save fails</td><td>{roll(result.save_on)}</td><td>{pct(result.p_fail_save)}</td></tr>
            </tbody>
          </table>
        </section>
      )}
    </main>
  )
}
