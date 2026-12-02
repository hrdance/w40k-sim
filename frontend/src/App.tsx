import { useCallback, useState } from 'react'
import type { ReactNode } from 'react'
import { useSimulation, useUnit } from './api/hooks'
import { Header, type Phase } from './components/Header'
import { ModelTable } from './components/ModelTable'
import { PickerOverlay, ResultsBar, ResultsSheet, UnitButton } from './components/Phone/Phone'
import { ResultsPanel } from './components/ResultsPanel/ResultsPanel'
import { UnitCard } from './components/UnitCard'
import { UnitPicker } from './components/UnitPicker/UnitPicker'
import { WargearSelector, type WeaponSelection } from './components/WargearSelector/WargearSelector'
import { useRecentUnits } from './hooks/recentUnits'
import { PHONE_QUERY, useDebounced, useEscape, useMediaQuery } from './hooks/ui'
import { defaultSelection, hasAbility, modelCounts, totalWounds, unitSizes } from './loadout'
import type { SimulateRequest, UnitSummary } from './types/api'

type Side = 'attacker' | 'defender'

export default function App() {
  const [attackerId, setAttackerId] = useState<string | null>(null)
  const [defenderId, setDefenderId] = useState<string | null>(null)
  const [weapons, setWeapons] = useState<WeaponSelection>({})
  const [phase, setPhase] = useState<Phase>('shooting')
  // Chosen unit sizes; null means the smallest the unit can be taken at.
  const [attackerSize, setAttackerSize] = useState<number | null>(null)
  const [defenderSize, setDefenderSize] = useState<number | null>(null)
  // Whether the defender has the benefit of cover. Only ranged attacks are
  // affected, so it's ignored (and hidden) in the melee phase.
  const [inCover, setInCover] = useState(false)
  // The attack's situation, for abilities that depend on it: Rapid Fire and
  // Melta (half range), Heavy (stationary), Lance (charged).
  const [halfRange, setHalfRange] = useState(false)
  const [stationary, setStationary] = useState(false)
  const [charged, setCharged] = useState(false)

  const isPhone = useMediaQuery(PHONE_QUERY)
  const [picking, setPicking] = useState<Side | null>(null)
  const [sheetOpen, setSheetOpen] = useState(false)
  const { recent, remember } = useRecentUnits()
  const closePicker = useCallback(() => setPicking(null), [])
  const closeSheet = useCallback(() => setSheetOpen(false), [])
  // Desktop: which card has its picker open to change the unit.
  const [changing, setChanging] = useState<Side | null>(null)
  const stopChanging = useCallback(() => setChanging(null), [])
  useEscape(changing !== null, stopChanging)

  const attacker = useUnit(attackerId)
  const defender = useUnit(defenderId)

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

  const chooseAttacker = (unit: UnitSummary) => {
    remember(unit)
    setChanging(null)
    if (unit.id === attackerId) return
    setAttackerId(unit.id)
    setAttackerSize(null)
    setWeapons({})
  }
  // Switching phase hides the other phase's weapons, so drop the selection
  // rather than silently simulating weapons the user can no longer see; the
  // new phase's defaults are filled in above.
  const choosePhase = (next: Phase) => {
    if (next === phase) return
    setPhase(next)
    setWeapons({})
  }
  const chooseDefender = (unit: UnitSummary) => {
    remember(unit)
    setChanging(null)
    if (unit.id === defenderId) return
    setDefenderId(unit.id)
    setDefenderSize(null)
  }
  // The new attacker starts on its default loadout, even when both sides
  // were the same unit.
  const swap = () => {
    setAttackerId(defenderId)
    setDefenderId(attackerId)
    setAttackerSize(defenderSize)
    setDefenderSize(attackerSize)
    setWeapons({})
    setDefaultsFor(null)
  }

  // Stealth units always have cover against ranged attacks (the API applies
  // it), so there's nothing to choose.
  const defenderStealth = defenderUnit ? hasAbility(defenderUnit, 'stealth') : false

  // Only offer the situation toggles the attacker's weapons for this phase use.
  const phaseWeapons = (attackerUnit?.weapons ?? []).filter((w) => (phase === 'shooting') === (w.type === 'ranged'))
  const uses = (...names: string[]) => phaseWeapons.some((w) => w.keywords.some((k) => names.includes(k.name)))
  const offerHalfRange = phase === 'shooting' && uses('rapid fire', 'melta')
  const offerStationary = phase === 'shooting' && uses('heavy')
  const offerCharged = phase === 'melee' && uses('lance')

  const defenderWounds =
    defenderUnit && effectiveDefenderSize ? totalWounds(defenderUnit, effectiveDefenderSize) : null

  const selected = Object.entries(weapons).map(([id, count]) => ({ weapon_id: Number(id), count }))
  const missing = !attackerId
    ? 'Choose an attacking unit'
    : !defenderId
      ? 'Choose a defending unit'
      : !attackerUnit || !defenderUnit
        ? 'Loading units…'
        : selected.length === 0
          ? 'Select at least one weapon'
          : null

  // Recalculate whenever the inputs change, once they've settled for a
  // moment (so typing a count or tapping a stepper doesn't send a request
  // per keystroke). The request travels as a string so the debounce can
  // tell when it really changed.
  const requestKey =
    missing || !attackerId || !defenderId
      ? null
      : JSON.stringify({
          attacker_id: attackerId,
          defender_id: defenderId,
          defender_size: effectiveDefenderSize,
          weapons: selected,
          in_cover: phase === 'shooting' && inCover && !defenderStealth,
          half_range: offerHalfRange && halfRange,
          stationary: offerStationary && stationary,
          charged: offerCharged && charged,
        } satisfies SimulateRequest)
  const settledKey = useDebounced(requestKey, 250)
  const simulation = useSimulation(settledKey && requestKey ? (JSON.parse(settledKey) as SimulateRequest) : null)
  const result = requestKey ? simulation.data : undefined
  const updating = requestKey !== null && (settledKey !== requestKey || simulation.isFetching)

  const attackerCard = (
    <UnitCard
      side="attacker"
      label="Attacker"
      unit={attacker.data}
      isLoading={attacker.isFetching && !attacker.data}
      error={attacker.error}
      emptyText="Choose an attacking unit above."
      size={effectiveAttackerSize ?? undefined}
      onSizeChange={setAttackerSize}
      compact={isPhone}
      picker={
        isPhone ? undefined : (
          <UnitPicker title="Attacker" side="attacker" selectedId={attackerId} recent={recent} onSelect={chooseAttacker} />
        )
      }
      pickerOpen={changing === 'attacker'}
      onPickerOpenChange={(open) => setChanging(open ? 'attacker' : null)}
    >
      <ModelTable
        models={attacker.data?.models ?? []}
        counts={attackerUnit && effectiveAttackerSize ? modelCounts(attackerUnit, effectiveAttackerSize) : undefined}
        compact={isPhone}
      />
      {offerHalfRange && (
        <Toggle checked={halfRange} onChange={setHalfRange} label="Within half range">
          Rapid Fire adds attacks, Melta adds damage
        </Toggle>
      )}
      {offerStationary && (
        <Toggle checked={stationary} onChange={setStationary} label="Remained stationary">
          Heavy weapons get +1 to hit
        </Toggle>
      )}
      {offerCharged && (
        <Toggle checked={charged} onChange={setCharged} label="Charged this turn">
          Lance weapons get +1 to wound
        </Toggle>
      )}
      <h4 className="card-subheading">Weapons</h4>
      <WargearSelector
        weapons={attacker.data?.weapons ?? []}
        phase={phase}
        selection={weapons}
        onChange={setWeapons}
        compact={isPhone}
      />
    </UnitCard>
  )

  const defenderCard = (
    <UnitCard
      side="defender"
      label="Defender"
      unit={defender.data}
      isLoading={defender.isFetching && !defender.data}
      error={defender.error}
      emptyText="Choose a defending unit above."
      size={effectiveDefenderSize ?? undefined}
      onSizeChange={setDefenderSize}
      sizeNote={defenderWounds !== null && `${defenderWounds} wounds in total`}
      compact={isPhone}
      picker={
        isPhone ? undefined : (
          <UnitPicker title="Defender" side="defender" selectedId={defenderId} recent={recent} onSelect={chooseDefender} />
        )
      }
      pickerOpen={changing === 'defender'}
      onPickerOpenChange={(open) => setChanging(open ? 'defender' : null)}
    >
      <ModelTable
        models={defender.data?.models ?? []}
        counts={defenderUnit && effectiveDefenderSize ? modelCounts(defenderUnit, effectiveDefenderSize) : undefined}
        compact={isPhone}
      />
      {phase === 'shooting' && defenderStealth && (
        <p className="cover-toggle">
          <span className="cover-tag">cover</span>
          <span>
            Stealth: always has the Benefit of Cover against ranged attacks{' '}
            <span className="muted">(−1 BS, unless they ignore cover)</span>
          </span>
        </p>
      )}
      {phase === 'shooting' && !defenderStealth && (
        <label className="cover-toggle">
          <input type="checkbox" checked={inCover} onChange={(e) => setInCover(e.target.checked)} />
          <span>
            Benefit of Cover <span className="muted">(ranged attacks get −1 BS, unless they ignore cover)</span>
          </span>
        </label>
      )}
      {(defender.data?.models.length ?? 0) > 1 && (
        <p className="hint">
          Attacks go to the rank and file first and leaders last. Damage beyond what a model has left is lost.
        </p>
      )}
    </UnitCard>
  )

  if (isPhone)
    return (
      <div className="app-phone">
        <Header phase={phase} onPhaseChange={choosePhase} />

        <div className="unit-bar">
          <UnitButton
            side="attacker"
            label="Attacker"
            name={attacker.data?.name ?? (attackerId ? 'Loading…' : 'Choose a unit')}
            onClick={() => setPicking('attacker')}
          />
          <div className="unit-bar-row">
            <UnitButton
              side="defender"
              label="Defender"
              name={defender.data?.name ?? (defenderId ? 'Loading…' : 'Choose a unit')}
              onClick={() => setPicking('defender')}
            />
            <button
              type="button"
              className="icon-button swap-button"
              aria-label="Swap attacker and defender"
              title="Swap attacker and defender"
              onClick={swap}
            >
              ⇅
            </button>
          </div>
        </div>

        <main className="phone-main">
          {attackerCard}
          {defenderCard}
          <p className="phone-credit muted">
            Data{' '}
            <a href="https://wahapedia.ru/wh40k11ed/the-rules/data-export" target="_blank" rel="noreferrer">
              powered by Wahapedia
            </a>
          </p>
        </main>

        <ResultsBar
          result={result}
          missing={missing}
          error={simulation.error}
          updating={updating}
          onOpen={() => setSheetOpen(true)}
        />

        <PickerOverlay
          side="attacker"
          title="Attacker"
          open={picking === 'attacker'}
          selectedId={attackerId}
          recent={recent}
          onSelect={chooseAttacker}
          onClose={closePicker}
        />
        <PickerOverlay
          side="defender"
          title="Defender"
          open={picking === 'defender'}
          selectedId={defenderId}
          recent={recent}
          onSelect={chooseDefender}
          onClose={closePicker}
        />
        {sheetOpen && result && <ResultsSheet result={result} stale={updating} onClose={closeSheet} />}
      </div>
    )

  return (
    <div className="app">
      <Header phase={phase} onPhaseChange={choosePhase} />

      <main className="main">
        {/* The unit cards scroll on their own so the results below them
            always stay on screen. */}
        <div className="main-scroll">
          <div className="cards">
            {attackerCard}
            {defenderCard}
          </div>
        </div>

        <div className="results-dock">
          {result ? (
            <ResultsPanel result={result} stale={updating} />
          ) : (
            <p className="results-status" aria-live="polite">
              {simulation.isError ? (
                <span className="error">{simulation.error.message}</span>
              ) : (
                <span className="muted">{missing ?? 'Calculating…'}</span>
              )}
            </p>
          )}
          {result && simulation.isError && <p className="error results-status">{simulation.error.message}</p>}
        </div>
      </main>
    </div>
  )
}

/** A checkbox for one part of the attack's situation, with what it changes. */
function Toggle({ checked, onChange, label, children }: {
  checked: boolean
  onChange: (checked: boolean) => void
  label: string
  children: ReactNode
}) {
  return (
    <label className="cover-toggle">
      <input type="checkbox" checked={checked} onChange={(e) => onChange(e.target.checked)} />
      <span>
        {label} <span className="muted">({children})</span>
      </span>
    </label>
  )
}
