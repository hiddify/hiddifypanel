import { reactive, ref } from 'vue'
import { getHttp } from '@/core/api/client'

/** One published version of the panel on GitHub */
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
  /** the latest release and the latest pre-release (only while it is ahead of the release) */
  release: PanelRelease | null
  prerelease: PanelRelease | null
  previous_release: string | null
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

/** What changed from ``base`` to ``head``: GitHub's compare of the two tags, grouped */
export interface PanelChanges {
  base: string
  head: string
  total: number
  /** GitHub listed only part of the commits (it stops at 250) */
  partial: boolean
  url: string
  groups: { kind: ChangeKind; items: PanelChange[] }[]
}

const changesAsked = new Map<string, Promise<PanelChanges>>()

/** The changes between two versions; each pair is asked once per page load (the server keeps it a week) */
export function loadPanelChanges(base: string, head: string): Promise<PanelChanges> {
  const key = `${base}...${head}`
  let run = changesAsked.get(key)
  if (!run) {
    run = getHttp()
      .get<PanelChanges>('panel-version/changes/', { params: { base, head }, timeout: 30_000 })
      .then(({ data }) => data)
    // a failed look can be tried again
    run.catch(() => changesAsked.delete(key))
    changesAsked.set(key, run)
  }
  return run
}

/** Shared by the bell (its update notice) and the Update card on the Actions page */
export const panelUpdate = ref<PanelUpdateStatus | null>(null)

let pending: Promise<PanelUpdateStatus | null> | null = null

/** ``force``: the server asks GitHub now instead of giving its answer of the day */
export function loadPanelUpdate(force = false): Promise<PanelUpdateStatus | null> {
  if (pending && !force) return pending
  const run = getHttp()
    .get<PanelUpdateStatus>('panel-version/', { params: force ? { force: 1 } : {}, timeout: 20_000 })
    .then(({ data }) => (panelUpdate.value = data))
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
