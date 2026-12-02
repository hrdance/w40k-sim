import type { ReactNode } from 'react'
import type { UnitDetail } from '../types/api'

interface Props {
  side: 'attacker' | 'defender'
  label: string
  unit: UnitDetail | undefined
  isLoading: boolean
  error: Error | null
  /** Shown when there's no unit and no picker to choose one with */
  emptyText?: string
  /** Chosen unit size (number of models); one of unit.costs */
  size?: number
  onSizeChange?: (size: number) => void
  /** Shown under the size toggle, e.g. the unit's total wounds */
  sizeNote?: ReactNode
  /** Leave out the keywords, to save space on narrow screens */
  compact?: boolean
  /** A unit picker to show in the card: always while no unit is chosen,
   *  and on demand (pickerOpen) to change it. Kept mounted while hidden so
   *  it remembers the faction and search. */
  picker?: ReactNode
  pickerOpen?: boolean
  onPickerOpenChange?: (open: boolean) => void
  children?: ReactNode
}

/** A main-area card showing one selected unit: header, keywords, points,
 *  and on desktop the picker to choose it. */
export function UnitCard({
  side,
  label,
  unit,
  isLoading,
  error,
  emptyText,
  size,
  onSizeChange,
  sizeNote,
  compact,
  picker,
  pickerOpen = false,
  onPickerOpenChange,
  children,
}: Props) {
  const showPicker = picker !== undefined && (pickerOpen || (!unit && !isLoading))
  return (
    <section className={`card unit-card unit-card-${side}`} aria-label={label}>
      <div className="card-top">
        <div className="card-eyebrow">{label}</div>
        {picker !== undefined && unit && onPickerOpenChange && (
          <button
            type="button"
            className="change-unit"
            aria-expanded={pickerOpen}
            onClick={() => onPickerOpenChange(!pickerOpen)}
          >
            {pickerOpen ? 'Cancel' : 'Change unit'}
          </button>
        )}
      </div>
      {picker !== undefined && (
        <div className="card-picker" hidden={!showPicker}>
          {picker}
        </div>
      )}
      {error ? (
        <p className="error">{error.message}</p>
      ) : isLoading ? (
        <p className="muted">Loading…</p>
      ) : !unit ? (
        emptyText && !showPicker && <p className="muted empty">{emptyText}</p>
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
            {unit.costs.length > 1 && onSizeChange ? (
              <div className="size-toggle" role="radiogroup" aria-label={`${label} unit size`}>
                {unit.costs.map((c) => (
                  <button
                    key={c.models}
                    type="button"
                    role="radio"
                    aria-checked={size === c.models}
                    className={size === c.models ? 'active' : undefined}
                    onClick={() => onSizeChange(c.models)}
                  >
                    {c.models} models <span className="size-points">{c.points} pts</span>
                  </button>
                ))}
              </div>
            ) : (
              unit.costs.length > 0 && (
                <span className="points">
                  {unit.costs.map((c) => `${c.models} model${c.models === 1 ? '' : 's'}: ${c.points} pts`).join(' · ')}
                </span>
              )
            )}
          </div>
          {sizeNote && <p className="size-note">{sizeNote}</p>}
          {!compact && (
            <div className="chips unit-keywords">
              {unit.keywords
                .filter((k) => !k.is_faction_keyword)
                .map((k) => (
                  <span key={k.keyword} className="chip">
                    {k.keyword}
                  </span>
                ))}
            </div>
          )}
          {children}
        </>
      )}
    </section>
  )
}
