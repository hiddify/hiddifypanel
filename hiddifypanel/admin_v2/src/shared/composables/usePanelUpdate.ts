import { reactive, ref } from 'vue'
import { getHttp } from '@/core/api/client'

/** The panel's tracks */
export type PanelTrack = 'release' | 'beta'

/** The latest version of a track on GitHub */
export interface PanelRelease {
  version: string
  /** ISO time it was published */
  date: string | null
  url: string | null
  /** the release's own notes (markdown), '' when it has none */
  notes: string
}

/** The panel's version against the latest release (the server asks GitHub at most once a day, or on "Check now") */
export interface PanelUpdateStatus {
  current: string
  latest: string | null
  outdated: boolean
  channel: 'release' | 'beta' | 'develop'
  /** unix seconds of the server's last look */
  checked_at: number | null
  error: string | null
  release: PanelRelease | null
  beta: PanelRelease | null
}

/** The changelog's groups: Conventional Commits types */
export type ChangeKind = 'feat' | 'fix' | 'perf' | 'style' | 'other'

export interface PanelChange {
  text: string
  scope: string
  sha: string
  url: string
  date: string | null
  /** the pull request, when the commit names one */
  pr: string | null
}

/** What changed in a track's latest version (since the version before it), grouped */
export interface PanelChanges {
  track: PanelTrack
  version: string
  base: string
  total: number
  /** GitHub listed only part of the commits (it stops at 250) */
  partial: boolean
  url: string
  groups: { kind: ChangeKind; items: PanelChange[] }[]
}

const changesAsked = new Map<string, Promise<PanelChanges>>()

/** What changed in a track's latest version; asked once per page load and version (the server keeps it a week).
 *  The server refuses (409) when its latest version of the track is no longer ``version``: see ``isStaleVersion``. */
export function loadPanelChanges(track: PanelTrack, version: string): Promise<PanelChanges> {
  const key = `${track}:${version}`
  let run = changesAsked.get(key)
  if (!run) {
    run = getHttp()
      .get<PanelChanges>('panel-version/changes/', { params: { track, version }, timeout: 30_000 })
      .then(({ data }) => data)
    // a failed look can be tried again
    run.catch(() => changesAsked.delete(key))
    changesAsked.set(key, run)
  }
  return run
}

/** The changes were asked for a version the server no longer names: the versions are loaded again */
export function isStaleVersion(error: unknown): boolean {
  return (error as { response?: { status?: number } })?.response?.status === 409
}

/** Shared by the bell (its update notice) and the Update card on the Actions page */
export const panelUpdate = ref<PanelUpdateStatus | null>(null)

let pending: Promise<PanelUpdateStatus | null> | null = null
/** Only the latest request writes the answer: an older one coming back later (a page load overtaken by "Check now")
 *  would put back a stale answer */
let asked = 0

/** ``force``: the server asks GitHub now instead of giving its answer of the day */
export function loadPanelUpdate(force = false): Promise<PanelUpdateStatus | null> {
  if (pending && !force) return pending
  const mine = ++asked
  const run = getHttp()
    .get<PanelUpdateStatus>('panel-version/', { params: force ? { force: 1 } : {}, timeout: 20_000 })
    .then(({ data }) => {
      if (mine === asked) panelUpdate.value = data
      return data
    })
    .catch(() => null)
    .finally(() => {
      if (pending === run) pending = null
    })
  pending = run
  return run
}

/** The Update card's check, shared by its button (beside Update) and its version box */
export const panelCheck = reactive({ checking: false, asked: false, failed: false })

export async function checkPanelUpdate() {
  if (panelCheck.checking) return
  panelCheck.checking = true
  panelCheck.failed = false
  // at least a beat of the turning arrows: an answer from cache is instant
  const [answer] = await Promise.all([loadPanelUpdate(true), new Promise((done) => setTimeout(done, 700))])
  panelCheck.failed = !answer
  panelCheck.asked = true
  panelCheck.checking = false
}
