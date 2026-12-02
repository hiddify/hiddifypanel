import type { PanelTrack, PanelUpdateStatus } from '@/shared/composables/usePanelUpdate'

/** Each track's icon and colour, as Settings' Package Update Mode shows them: release green, beta orange */
export const TRACK_LOOK: Record<PanelTrack, { icon: string; color: string }> = {
  release: { icon: 'pi pi-verified', color: 'var(--p-green-500)' },
  beta: { icon: 'pi pi-wrench', color: 'var(--p-orange-500)' },
}

/** The tracks, left to right */
export const TRACKS: PanelTrack[] = ['release', 'beta']

/** The track this panel follows: release, else beta (a beta or develop install also looks at pre-releases) */
export function ownTrack(status: PanelUpdateStatus | null): PanelTrack {
  return !status || status.channel === 'release' ? 'release' : 'beta'
}
