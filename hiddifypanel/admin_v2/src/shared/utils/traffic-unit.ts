import { unitLabel } from '@/shared/utils/format-metrics'

/** A terabyte in the traffic fields: 1024 GB, as the panel counts sizes everywhere (formatBytes). */
export const GB_PER_TB = 1024

export type TrafficUnit = 'GB' | 'TB'

/** The unit a value in GB reads best in: TB from 1024 GB. */
export function bestTrafficUnit(gb: number | null | undefined): TrafficUnit {
  return gb !== null && gb !== undefined && gb >= GB_PER_TB ? 'TB' : 'GB'
}

const trim = (value: number, digits: number) => String(Math.round(value * 10 ** digits) / 10 ** digits)

/** A value in GB as text in its best unit, e.g. `1.5 TB`, `750 GB` (`ترا` / `گیگ` in Persian). */
export function trafficText(gb: number): string {
  const unit = bestTrafficUnit(gb)
  return `${unit === 'TB' ? trim(gb / GB_PER_TB, 3) : trim(gb, 2)} ${unitLabel(unit)}`
}

const READ_UNITS = ['MB', 'GB', 'TB', 'PB'] as const

/** A value in GB in the unit it reads best in, MB to PB (1024 each): `512 MB` for 0.5 GB, `2 PB` for 2048 TB. */
export function trafficReadout(gb: number): { value: string; unit: (typeof READ_UNITS)[number]; text: string } {
  let value = gb * 1024
  let i = 0
  while (i < READ_UNITS.length - 1 && Math.abs(value) >= 1024) {
    value /= 1024
    i++
  }
  const unit = READ_UNITS[i]!
  const shown = trim(value, value >= 100 ? 0 : 2)
  return { value: shown, unit, text: `${shown} ${unitLabel(unit)}` }
}
