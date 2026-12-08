import { unitLabel } from '@/shared/utils/format-metrics'

/** A terabyte in the traffic fields: 1000 GB, as people count it (1000 GB typed becomes 1 TB). */
export const GB_PER_TB = 1000

export type TrafficUnit = 'GB' | 'TB'

/** The unit a value in GB reads best in: TB from 1000 GB. */
export function bestTrafficUnit(gb: number | null | undefined): TrafficUnit {
  return gb !== null && gb !== undefined && gb >= GB_PER_TB ? 'TB' : 'GB'
}

/** A value in GB as text in its best unit, e.g. `1.5 TB`, `750 GB` (`ترا` / `گیگ` in Persian). */
export function trafficText(gb: number): string {
  const unit = bestTrafficUnit(gb)
  const value = unit === 'TB' ? Math.round((gb / GB_PER_TB) * 1000) / 1000 : Math.round(gb * 100) / 100
  return `${value} ${unitLabel(unit)}`
}
