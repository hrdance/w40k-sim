// Pieces of the phone layout: the results bar pinned to the bottom and the
// results sheet it opens.

import { useEffect, useRef } from 'react'
import { num, pct } from '../../format'
import { useEscape, useSwipe } from '../../hooks/ui'
import type { SimulateResponse } from '../../types/api'
import { ResultsPanel } from '../ResultsPanel/ResultsPanel'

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
