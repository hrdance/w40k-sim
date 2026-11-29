import { useHealth } from '../api/hooks'

export function Header() {
  const health = useHealth()
  const stamp = health.data?.data?.source_stamp.split(' ')[0]

  return (
    <header className="header">
      <div className="brand">
        <span className="brand-mark" aria-hidden="true">⚔</span>
        <span className="brand-name">w40k-sim</span>
        <span className="brand-tag">Expected damage calculator</span>
      </div>
      <div className="header-meta">
        {health.isError && <span className="status status-error">API offline</span>}
        {health.data?.status === 'loading' && <span className="status">Loading unit data…</span>}
        {stamp && (
          <span>
            Data:{' '}
            <a href="https://wahapedia.ru/wh40k11ed/the-rules/data-export" target="_blank" rel="noreferrer">
              powered by Wahapedia
            </a>{' '}
            · {stamp}
          </span>
        )}
      </div>
    </header>
  )
}
