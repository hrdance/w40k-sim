import { useHealth } from '../api/hooks'

const REPO_URL = 'https://github.com/hrdance/w40k-sim'

export type Phase = 'shooting' | 'melee'

const PHASES: { value: Phase; label: string }[] = [
  { value: 'shooting', label: 'Shooting' },
  { value: 'melee', label: 'Melee' },
]

interface Props {
  phase: Phase
  onPhaseChange: (phase: Phase) => void
}

export function Header({ phase, onPhaseChange }: Props) {
  const health = useHealth()

  return (
    <header className="header">
      <div className="brand">
        <span className="brand-mark" aria-hidden="true">⚔</span>
        <span className="brand-name">w40k-sim</span>
        <span className="brand-tag">Expected damage calculator</span>
      </div>
      <div className="phase-toggle" role="radiogroup" aria-label="Attack type">
        {PHASES.map((p) => (
          <button
            key={p.value}
            type="button"
            role="radio"
            aria-checked={phase === p.value}
            className={phase === p.value ? 'active' : undefined}
            onClick={() => onPhaseChange(p.value)}
          >
            {p.label}
          </button>
        ))}
      </div>
      <div className="header-meta">
        {health.isError && <span className="status status-error">API offline</span>}
        {health.data?.status === 'loading' && <span className="status">Loading unit data…</span>}
        <a className="header-credit" href={REPO_URL} target="_blank" rel="noreferrer">
          GitHub
        </a>
      </div>
    </header>
  )
}
