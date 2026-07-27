import { assetClassLabel, driftAngle, formatPct } from '../lib/dashboard'
import type { DriftRow } from '../lib/dashboard'

export function Gauge({ asset_class, target_pct, actual_pct, drift_pct }: DriftRow) {
  const angle = driftAngle(drift_pct)
  const sign = drift_pct >= 0 ? '+' : ''
  const direction = drift_pct >= 0 ? 'over' : 'under'

  return (
    <div className="gauge-card">
      <div className="label">{assetClassLabel(asset_class)}</div>
      <svg className="gauge-svg" viewBox="0 0 120 70" aria-hidden="true">
        <path className="gauge-track" d="M12,62 A50,50 0 0 1 108,62" />
        <line className="gauge-tick" x1="12" y1="62" x2="20" y2="62" />
        <line className="gauge-tick" x1="60" y1="12" x2="60" y2="20" />
        <line className="gauge-tick" x1="108" y1="62" x2="100" y2="62" />
        <line
          className="gauge-needle"
          x1="60"
          y1="62"
          x2="60"
          y2="20"
          style={{ transform: `rotate(${angle}deg)` }}
        />
        <circle className="gauge-pivot" cx="60" cy="62" r="3.5" />
      </svg>
      <div className="gauge-readout">
        <div className="gauge-actual">{formatPct(actual_pct)}</div>
        <div className="gauge-target">target {formatPct(target_pct)}</div>
        <span className={`gauge-drift ${drift_pct >= 0 ? 'pos' : 'neg'}`}>
          {sign}
          {drift_pct.toFixed(2)} {direction}
        </span>
      </div>
    </div>
  )
}
