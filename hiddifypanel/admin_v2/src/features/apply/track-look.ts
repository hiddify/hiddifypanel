import { optionIcon } from '@/features/settings/option-icons'
import type { PanelTrack, PanelUpdateStatus } from '@/shared/composables/usePanelUpdate'

/** The tracks, left to right */
export const TRACKS: PanelTrack[] = ['release', 'beta']

/** A track's (or channel's) icon and colour: Settings' own for Package Update Mode (release green, beta orange,
 *  develop red) */
export function trackLook(mode: string): { icon: string; color: string } {
  const look = optionIcon('package_mode', mode)
  return { icon: look?.icon ?? 'pi pi-verified', color: look?.color ?? 'var(--p-green-500)' }
}

/** The track this panel follows; none on a develop install (it updates to the dev branch, not to a tag) */
export function ownTrack(status: PanelUpdateStatus | null): PanelTrack | null {
  if (status?.channel === 'develop') return null
  return status?.channel === 'beta' ? 'beta' : 'release'
}
