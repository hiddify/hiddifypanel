import type { PanelTrack, PanelUpdateStatus } from '@/shared/composables/usePanelUpdate'

/** Each track's icon and colour, as Settings' Package Update Mode shows them: release green, beta orange, develop red */
export const TRACK_LOOK: Record<PanelTrack, { icon: string; color: string }> = {
  release: { icon: 'pi pi-verified', color: 'var(--p-green-500)' },
  beta: { icon: 'pi pi-wrench', color: 'var(--p-orange-500)' },
  develop: { icon: 'pi pi-code', color: 'var(--p-red-500)' },
}

/** The tracks to show, left to right: release and beta, and develop only on a develop install (it cannot be chosen in
 *  the panel; it is installed from the command line) */
export function shownTracks(status: PanelUpdateStatus | null): PanelTrack[] {
  return status?.installed ? ['release', 'beta', 'develop'] : ['release', 'beta']
}

/** The track this panel follows */
export function ownTrack(status: PanelUpdateStatus | null): PanelTrack {
  if (status?.installed) return 'develop'
  return status?.channel === 'beta' ? 'beta' : 'release'
}
