import { useState } from 'react'
import { useSimulate, useUnit } from './api/hooks'
import { Header, type Phase } from './components/Header'
import { ModelTable } from './components/ModelTable'
import { ResultsPanel } from './components/ResultsPanel/ResultsPanel'
import { UnitCard } from './components/UnitCard'
import { UnitPicker } from './components/UnitPicker/UnitPicker'
import { WargearSelector, type WeaponSelection } from './components/WargearSelector/WargearSelector'
import { defaultSelection } from './loadout'

export default function App() {
  const [attackerId, setAttackerId] = useState<string | null>(null)
  const [defenderId, setDefenderId] = useState<string | null>(null)
  const [weapons, setWeapons] = useState<WeaponSelection>({})
  const [targetLine, setTargetLine] = useState<number | null>(null)
  const [phase, setPhase] = useState<Phase>('shooting')

  const attacker = useUnit(attackerId)
  const defender = useUnit(defenderId)
  const simulation = useSimulate()

  // Start each attacker (and each phase) on its default loadout, once its
  // data has loaded. Done during render rather than in an effect so the
  // first paint already shows the ticks.
  const [defaultsFor, setDefaultsFor] = useState<string | null>(null)
  const defaultsKey = attacker.data && attacker.data.id === attackerId ? `${attackerId}:${phase}` : null
  if (attacker.data && defaultsKey && defaultsKey !== defaultsFor) {
    setDefaultsFor(defaultsKey)
    setWeapons(defaultSelection(attacker.data, phase))
  }

  // Any change to the inputs makes the last result out of date, so clear it.
  const changed = () => simulation.reset()

  const chooseAttacker = (id: string) => {
    if (id === attackerId) return
    setAttackerId(id)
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
    setTargetLine(null)
    changed()
  }

  // Default target: the rank-and-file profile, i.e. fewest wounds, and on a
  // tie the later line (leaders like Sergeants and Nobs usually come first
  // or have more wounds). Matches the backend's default.
  const defenderModels = defender.data?.models ?? []
  const rankAndFile = defenderModels.reduce<(typeof defenderModels)[number] | undefined>(
    (best, m) => (!best || m.wounds < best.wounds || (m.wounds === best.wounds && m.line > best.line) ? m : best),
    undefined,
  )
  const effectiveTargetLine = targetLine ?? rankAndFile?.line ?? null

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
      defender_model_line: effectiveTargetLine,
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
        <div className="cards">
          <UnitCard
            side="attacker"
            label="Attacker"
            unit={attacker.data}
            isLoading={attacker.isFetching && !attacker.data}
            error={attacker.error}
            emptyText="Choose an attacking unit from the sidebar."
          >
            <ModelTable models={attacker.data?.models ?? []} />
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
          >
            <ModelTable
              models={defenderModels}
              selectedLine={effectiveTargetLine ?? undefined}
              onSelectLine={(line) => {
                setTargetLine(line)
                changed()
              }}
            />
            {defenderModels.length > 1 && (
              <p className="hint">Pick which model profile the attacks are made against.</p>
            )}
          </UnitCard>
        </div>

        <div className="actions">
          <button type="button" className="primary" onClick={calculate} disabled={!!missing || simulation.isPending}>
            {simulation.isPending ? 'Calculating…' : 'Calculate expected damage'}
          </button>
          {missing && <span className="muted">{missing}</span>}
          {simulation.isError && <span className="error">{simulation.error.message}</span>}
        </div>

        {simulation.data && <ResultsPanel result={simulation.data} />}
      </main>
    </div>
  )
}
