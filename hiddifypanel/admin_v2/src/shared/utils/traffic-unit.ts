import { unitLabel } from '@/shared/utils/format-metrics'

/** A terabyte in the traffic fields: 1024 GB, as the panel counts sizes everywhere (formatBytes, sizeText). */
export const GB_PER_TB = 1024

export type TrafficUnit = 'GB' | 'TB'

/** Digits shown for an amount in TB (and accepted when typed in TB). */
export const TB_DIGITS = 3

/** The amount is exactly so many TB with at most TB_DIGITS decimals (1536 GB is 1.5 TB; 1500 GB is not: 1.46484375). */
function exactInTb(gb: number): boolean {
  const scaled = (gb / GB_PER_TB) * 10 ** TB_DIGITS
  return Math.abs(scaled - Math.round(scaled)) < 1e-6
}

/** The unit a value in GB is shown in: TB from 1024 GB when it is exact there (so an edit never shifts it), else GB. */
export function bestTrafficUnit(gb: number | null | undefined): TrafficUnit {
  return gb !== null && gb !== undefined && gb >= GB_PER_TB && exactInTb(gb) ? 'TB' : 'GB'
}

const numberText = (value: number, locale: string, digits: number) => new Intl.NumberFormat(locale, { maximumFractionDigits: digits }).format(value)

/**
 * A value in GB as text, in TB from 1024 GB (`1.5 TB`, `750 GB`; `ترا` / `گیگ` and Persian digits in Persian).
 * `round`: `floor` for an upper bound, `ceil` for a lower one, so the number shown can be typed and is allowed.
 */
export function trafficText(gb: number, locale: string, round: 'floor' | 'ceil' | 'nearest' = 'nearest'): string {
  const inTb = gb >= GB_PER_TB
  const digits = inTb ? TB_DIGITS : 2
  const p = 10 ** digits
  const raw = (inTb ? gb / GB_PER_TB : gb) * p
  const value = (round === 'floor' ? Math.floor(raw + 1e-9) : round === 'ceil' ? Math.ceil(raw - 1e-9) : Math.round(raw)) / p
  return `${numberText(value, locale, digits)} ${unitLabel(inTb ? 'TB' : 'GB', locale)}`
}

const READ_UNITS = ['MB', 'GB', 'TB', 'PB'] as const
export type ReadUnit = (typeof READ_UNITS)[number]

/** A value in GB in the unit it reads best in, MB to PB (1024 each): `512 MB` for 0.5 GB, `2 PB` for 2048 TB. */
export function trafficReadout(gb: number, locale: string): { unit: ReadUnit; text: string; exact: boolean } {
  let value = gb * 1024
  let i = 0
  while (i < READ_UNITS.length - 1 && Math.abs(value) >= 1024) {
    value /= 1024
    i++
  }
  const unit = READ_UNITS[i]!
  const digits = value >= 100 ? 0 : 2
  const exact = Math.abs(value * 10 ** digits - Math.round(value * 10 ** digits)) < 1e-6
  return { unit, exact, text: `${numberText(value, locale, digits)} ${unitLabel(unit, locale)}` }
}
