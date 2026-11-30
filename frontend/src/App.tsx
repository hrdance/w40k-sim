import { useState } from 'react'
import { useSimulate, useUnit } from './api/hooks'
import { Header, type Phase } from './components/Header'
import { ModelTable } from './components/ModelTable'
import { ResultsPanel } from './components/ResultsPanel/ResultsPanel'
import { UnitCard } from './components/UnitCard'
import { UnitPicker } from './components/UnitPicker/UnitPicker'
import { WargearSelector, type WeaponSelection } from './components/WargearSelector/WargearSelector'
import { defaultSelection, modelCounts, totalWounds, unitSizes } from './loadout'

export default function App() {
  const [attackerId, setAttackerId] = useState<string | null>(null)
  const [defenderId, setDefenderId] = useState<string | null>(null)
  const [weapons, setWeapons] = useState<WeaponSelection>({})
  const [phase, setPhase] = useState<Phase>('shooting')
  // Chosen unit sizes; null means the smallest the unit can be taken at.
  const [attackerSize, setAttackerSize] = useState<number | null>(null)
  const [defenderSize, setDefenderSize] = useState<number | null>(null)

  const attacker = useUnit(attackerId)
  const defender = useUnit(defenderId)
  const simulation = useSimulate()

  const attackerUnit = attacker.data?.id === attackerId ? attacker.data : undefined
  const defenderUnit = defender.data?.id === defenderId ? defender.data : undefined
  const effectiveAttackerSize = attackerUnit ? (attackerSize ?? unitSizes(attackerUnit)[0]) : null
  const effectiveDefenderSize = defenderUnit ? (defenderSize ?? unitSizes(defenderUnit)[0]) : null

  // Start each attacker, phase and unit size on its default loadout, once the
  // unit has loaded. Done during render rather than in an effect so the first
  // paint already shows the ticks.
  const [defaultsFor, setDefaultsFor] = useState<string | null>(null)
  const defaultsKey = attackerUnit ? `${attackerId}:${phase}:${effectiveAttackerSize}` : null
  if (attackerUnit && effectiveAttackerSize && defaultsKey !== defaultsFor) {
    setDefaultsFor(defaultsKey)
    setWeapons(defaultSelection(attackerUnit, phase, effectiveAttackerSize))
  }

  // Any change to the inputs makes the last result out of date, so clear it.
  const changed = () => simulation.reset()

  const chooseAttacker = (id: string) => {
    if (id === attackerId) return
    setAttackerId(id)
    setAttackerSize(null)
    setWeapons({})
    changed()
  }
  // Switching phase hides the other phase's weapons, so drop the selection
  // rather than silently simulating weapons the user can no longer see; the
  // new phase's defaults are filled in above.
  const choosePhase = (next: Phase) => {
    if (next === phase) return
    setPhase(next)
    setWeapons({})
    changed()
  }
  const chooseDefender = (id: string) => {
    if (id === defenderId) return
    setDefenderId(id)
    setDefenderSize(null)
    changed()
  }

  const defenderWounds =
    defenderUnit && effectiveDefenderSize ? totalWounds(defenderUnit, effectiveDefenderSize) : null

  const selected = Object.entries(weapons).map(([id, count]) => ({ weapon_id: Number(id), count }))
  const missing = !attackerId
    ? 'Choose an attacking unit'
    : !defenderId
      ? 'Choose a defending unit'
      : selected.length === 0
        ? 'Select at least one weapon'
        : null

  const calculate = () => {
    if (missing || !attackerId || !defenderId) return
    simulation.mutate({
      attacker_id: attackerId,
      defender_id: defenderId,
      defender_size: effectiveDefenderSize,
      weapons: selected,
    })
  }

  return (
    <div className="app">
      <Header phase={phase} onPhaseChange={choosePhase} />

      <aside className="sidebar">
        <UnitPicker title="Attacker" side="attacker" selectedId={attackerId} onSelect={chooseAttacker} />
        <UnitPicker title="Defender" side="defender" selectedId={defenderId} onSelect={chooseDefender} />
      </aside>

      <main className="main">
        {/* The unit cards scroll on their own so the button and results
            below them always stay on screen. */}
        <div className="main-scroll">
          <div className="cards">
            <UnitCard
              side="attacker"
              label="Attacker"
              unit={attacker.data}
              isLoading={attacker.isFetching && !attacker.data}
              error={attacker.error}
              emptyText="Choose an attacking unit from the sidebar."
              size={effectiveAttackerSize ?? undefined}
              onSizeChange={(n) => {
                setAttackerSize(n)
                changed()
              }}
            >
              <ModelTable
                models={attacker.data?.models ?? []}
                counts={attackerUnit && effectiveAttackerSize ? modelCounts(attackerUnit, effectiveAttackerSize) : undefined}
              />
              <h4 className="card-subheading">Weapons</h4>
              <WargearSelector
                weapons={attacker.data?.weapons ?? []}
                phase={phase}
                selection={weapons}
                onChange={(next) => {
                  setWeapons(next)
                  changed()
                }}
              />
            </UnitCard>

            <UnitCard
              side="defender"
              label="Defender"
              unit={defender.data}
              isLoading={defender.isFetching && !defender.data}
              error={defender.error}
              emptyText="Choose a defending unit from the sidebar."
              size={effectiveDefenderSize ?? undefined}
              onSizeChange={(n) => {
                setDefenderSize(n)
                changed()
              }}
              sizeNote={defenderWounds !== null && `${defenderWounds} wounds in total`}
            >
              <ModelTable
                models={defender.data?.models ?? []}
                counts={defenderUnit && effectiveDefenderSize ? modelCounts(defenderUnit, effectiveDefenderSize) : undefined}
              />
              {(defender.data?.models.length ?? 0) > 1 && (
                <p className="hint">
                  Attacks go to the rank and file first and leaders last. Damage beyond what a model has left
                  is lost.
                </p>
              )}
            </UnitCard>
          </div>
        </div>

        <div className="results-dock">
          <div className="actions">
            <button type="button" className="primary" onClick={calculate} disabled={!!missing || simulation.isPending}>
              {simulation.isPending ? 'Calculating…' : 'Calculate expected damage'}
            </button>
            {missing && <span className="muted">{missing}</span>}
            {simulation.isError && <span className="error">{simulation.error.message}</span>}
          </div>

          {simulation.data && <ResultsPanel result={simulation.data} />}
        </div>
      </main>
    </div>
  )
}
