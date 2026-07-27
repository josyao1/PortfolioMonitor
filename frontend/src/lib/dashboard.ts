export interface Position {
  ticker: string
  name: string
  shares: number
  price: number | null
  value: number
  pct: number
}

export interface DriftRow {
  asset_class: string
  target_pct: number
  actual_pct: number
  drift_pct: number
}

export interface DashboardData {
  total_value: number
  positions: Position[]
  drift_by_asset_class: DriftRow[]
  note: string
}

const currency = new Intl.NumberFormat('en-US', {
  style: 'currency',
  currency: 'USD',
  minimumFractionDigits: 2,
  maximumFractionDigits: 2,
})

export function formatCurrency(value: number): string {
  return currency.format(value)
}

export function formatPct(value: number): string {
  return `${value.toFixed(2)}%`
}

export function assetClassLabel(assetClass: string): string {
  switch (assetClass) {
    case 'us_equity':
      return 'US Equity'
    case 'intl_equity':
      return 'Intl Equity'
    case 'cash':
      return 'Cash'
    case 'bond':
      return 'Bond'
    default:
      return assetClass
  }
}

// Needle angle for a ±5-point gauge: drift beyond that band pins to the
// end of the dial rather than spinning past it.
export function driftAngle(driftPct: number): number {
  const clamped = Math.max(-5, Math.min(5, driftPct))
  return (clamped / 5) * 90
}
