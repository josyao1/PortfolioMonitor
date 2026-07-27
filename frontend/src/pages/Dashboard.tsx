import { useEffect, useState } from 'react'
import { apiGet } from '../lib/api'
import { formatCurrency, formatPct } from '../lib/dashboard'
import type { DashboardData } from '../lib/dashboard'
import { Gauge } from '../components/Gauge'
import { ChatWidget } from '../components/ChatWidget'
import './Dashboard.css'

export function Dashboard() {
  const [data, setData] = useState<DashboardData | null>(null)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    apiGet<DashboardData>('/api/dashboard')
      .then(setData)
      .catch((err: Error) => setError(err.message))
  }, [])

  if (error) {
    return (
      <div className="instrument">
        <div className="frame">
          <p className="state-message">Couldn't load the dashboard: {error}</p>
        </div>
      </div>
    )
  }

  if (!data) {
    return (
      <div className="instrument">
        <div className="frame">
          <p className="state-message">Reading the instruments…</p>
        </div>
      </div>
    )
  }

  const [dollars, cents] = formatCurrency(data.total_value).split('.')
  const maxPct = Math.max(...data.positions.map((p) => p.pct))

  return (
    <div className="instrument">
      <div className="frame">
        <header className="topbar">
          <div className="wordmark">
            Portfolio<span>Monitor</span> · Instrument
          </div>
          <div className="mode-switch" role="group" aria-label="View mode">
            <button className="active" aria-pressed="true">
              Numbers
            </button>
            <button aria-pressed="false">Advice</button>
          </div>
        </header>

        <section className="hero">
          <div>
            <p className="hero-eyebrow">Total value</p>
            <div className="hero-value">
              {dollars}
              <sup>.{cents}</sup>
            </div>
          </div>
          <div className="hero-meta">
            <p>
              Priced from live market quotes, refreshed roughly once a minute. Cash held at
              $1.00/unit.
            </p>
          </div>
        </section>

        <div className="section-label">
          <span className="num">01</span>
          <h2>Allocation vs. target</h2>
          <span className="rule" />
        </div>

        <div className="gauges">
          {data.drift_by_asset_class.map((row) => (
            <Gauge key={row.asset_class} {...row} />
          ))}
        </div>
        <p className="gauges-note">
          Drift = actual − target. Needle right of center means overweight, left means
          underweight. Scale is ±5 points, so a centered needle across the board reads as:
          nothing here needs acting on.
        </p>

        <div className="section-label">
          <span className="num">02</span>
          <h2>Holdings</h2>
          <span className="rule" />
        </div>

        <div className="holdings table-overflow">
          <table>
            <thead>
              <tr>
                <th>Ticker</th>
                <th className="num">Shares</th>
                <th className="num">Price</th>
                <th className="num">Value</th>
                <th className="num">% of portfolio</th>
              </tr>
            </thead>
            <tbody>
              {data.positions.map((p) => (
                <tr key={p.ticker}>
                  <td>
                    <span className="ticker">{p.ticker}</span>
                    <span className="ticker-name">{p.name}</span>
                  </td>
                  <td className="num">{p.shares.toFixed(2)}</td>
                  <td className="num">{p.price !== null ? formatCurrency(p.price) : '—'}</td>
                  <td className="num">{formatCurrency(p.value)}</td>
                  <td className="num">
                    <span className="pct-cell">
                      {formatPct(p.pct)}
                      <span className="bar-track">
                        <span
                          className="bar-fill"
                          style={{ width: `${(p.pct / maxPct) * 100}%` }}
                        />
                      </span>
                    </span>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>

        <footer>{data.note}</footer>
      </div>

      <ChatWidget />
    </div>
  )
}
