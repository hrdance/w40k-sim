// Pieces of the phone layout: the unit buttons at the top, the full-screen
// unit picker they open, the results bar pinned to the bottom and the
// results sheet it opens.

import { useEffect, useRef } from 'react'
import type { ReactNode } from 'react'
import { num, pct } from '../../format'
import { useEscape, useSwipe } from '../../hooks/ui'
import type { SimulateResponse, UnitSummary } from '../../types/api'
import { ResultsPanel } from '../ResultsPanel/ResultsPanel'
import { UnitPicker } from '../UnitPicker/UnitPicker'

type Side = 'attacker' | 'defender'

/** Shows the chosen unit for one side; tapping it opens the picker. */
export function UnitButton({ side, label, name, onClick }: { side: Side; label: string; name: ReactNode; onClick: () => void }) {
  return (
    <button type="button" className={`unit-button unit-button-${side}`} onClick={onClick}>
      <span>
        <span className="unit-button-label">{label}</span>
        <span className="unit-button-name">{name}</span>
      </span>
      <span aria-hidden="true">▾</span>
    </button>
  )
}

interface PickerOverlayProps {
  side: Side
  title: string
  open: boolean
  selectedId: string | null
  recent: UnitSummary[]
  onSelect: (unit: UnitSummary) => void
  onClose: () => void
}

/** A full-screen unit picker. It stays mounted while closed (just hidden)
 *  so it remembers the faction and search between visits. */
export function PickerOverlay({ side, title, open, selectedId, recent, onSelect, onClose }: PickerOverlayProps) {
  const ref = useRef<HTMLDivElement>(null)
  useEscape(open, onClose)
  useEffect(() => {
    if (open) ref.current?.querySelector<HTMLInputElement>('input[type="search"]')?.focus()
  }, [open])

  return (
    <div
      ref={ref}
      className={`overlay picker-overlay picker-overlay-${side}`}
      role="dialog"
      aria-modal="true"
      aria-label={`Choose ${title.toLowerCase()}`}
      hidden={!open}
    >
      <div className="overlay-head">
        <h2>Choose {title.toLowerCase()}</h2>
        <button type="button" className="icon-button" aria-label="Close" onClick={onClose}>
          ✕
        </button>
      </div>
      <UnitPicker
        title={title}
        side={side}
        selectedId={selectedId}
        recent={recent}
        onSelect={(unit) => {
          onSelect(unit)
          onClose()
        }}
      />
    </div>
  )
}

interface ResultsBarProps {
  result: SimulateResponse | undefined
  /** Why there's no result yet, such as "Choose a defending unit" */
  missing: string | null
  error: Error | null
  updating: boolean
  onOpen: () => void
}

/** The headline numbers, always on screen. Tap or swipe up for details. */
export function ResultsBar({ result, missing, error, updating, onOpen }: ResultsBarProps) {
  const swipe = useSwipe('up', onOpen)

  if (missing || !result)
    return (
      <div className="results-bar results-bar-empty" aria-live="polite">
        {error ? (
          <span className="error">{error.message}</span>
        ) : (
          <span className="muted">{missing ?? 'Calculating…'}</span>
        )}
      </div>
    )

  return (
    <button
      type="button"
      className={`results-bar${updating ? ' stale' : ''}`}
      onClick={onOpen}
      aria-label="Show full results"
      {...swipe}
    >
      <span className="results-bar-stats" aria-live="polite">
        <span>
          <strong className="results-bar-main">{num(result.expected_destroyed)}</strong>
          <span className="results-bar-label">of {result.defender_size} models</span>
        </span>
        <span>
          <strong>{num(result.expected_wounds_lost)}</strong>
          <span className="results-bar-label">of {result.defender_wounds} wounds</span>
        </span>
        <span>
          <strong>{pct(result.p_wiped)}</strong>
          <span className="results-bar-label">wipe</span>
        </span>
      </span>
      <span className="results-bar-more">{error ? <span className="error">{error.message}</span> : '▴ Details'}</span>
    </button>
  )
}

/** The full results, in a sheet that slides up over the page. */
export function ResultsSheet({ result, stale, onClose }: { result: SimulateResponse; stale: boolean; onClose: () => void }) {
  const swipe = useSwipe('down', onClose)
  const ref = useRef<HTMLButtonElement>(null)
  useEscape(true, onClose)
  useEffect(() => ref.current?.focus(), [])

  return (
    <div className="sheet-backdrop" onClick={onClose}>
      <section className="sheet" role="dialog" aria-modal="true" aria-label="Results" onClick={(e) => e.stopPropagation()}>
        <button ref={ref} type="button" className="sheet-handle" aria-label="Close results" onClick={onClose} {...swipe}>
          <span />
        </button>
        <div className="sheet-body">
          <ResultsPanel result={result} compact stale={stale} />
        </div>
      </section>
    </div>
  )
}
