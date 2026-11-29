import type { ReactNode } from 'react'
import type { UnitDetail } from '../types/api'

interface Props {
  side: 'attacker' | 'defender'
  label: string
  unit: UnitDetail | undefined
  isLoading: boolean
  error: Error | null
  emptyText: string
  children?: ReactNode
}

/** A main-area card showing one selected unit: header, keywords, points. */
export function UnitCard({ side, label, unit, isLoading, error, emptyText, children }: Props) {
  return (
    <section className={`card unit-card unit-card-${side}`} aria-label={label}>
      <div className="card-eyebrow">{label}</div>
      {error ? (
        <p className="error">{error.message}</p>
      ) : isLoading ? (
        <p className="muted">Loading…</p>
      ) : !unit ? (
        <p className="muted empty">{emptyText}</p>
      ) : (
        <>
          <div className="unit-heading">
            <h3>
              {unit.link ? (
                <a href={unit.link} target="_blank" rel="noreferrer" title="Open datasheet on Wahapedia">
                  {unit.name}
                </a>
              ) : (
                unit.name
              )}
            </h3>
            {unit.costs.length > 0 && (
              <span className="points">
                {unit.costs.map((c) => `${c.models} models: ${c.points} pts`).join(' · ')}
              </span>
            )}
          </div>
          <div className="chips unit-keywords">
            {unit.keywords
              .filter((k) => !k.is_faction_keyword)
              .map((k) => (
                <span key={k.keyword} className="chip">
                  {k.keyword}
                </span>
              ))}
          </div>
          {children}
        </>
      )}
    </section>
  )
}
