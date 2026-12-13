import { computed, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { tagsApi, type Tag, type TagColor, type TagKind } from './api'

/** macOS-like label colors; black follows the theme's text color so it stays visible in dark mode. */
export const TAG_COLORS: Record<TagColor, string> = {
  red: '#ff453a',
  orange: '#ff9f0a',
  green: '#30d158',
  blue: '#0a84ff',
  black: 'var(--p-text-color)',
}
export const COLOR_ORDER: TagColor[] = ['red', 'orange', 'green', 'blue', 'black']

// One list for the whole dashboard: the users and admins pages share it.
const tags = ref<Tag[]>([])
const loaded = ref(false)
let loading: Promise<void> | null = null

async function load(force = false) {
  if (loaded.value && !force) return
  // forced while a load runs: that one may have read the list before the change, so one more after it
  if (force && loading) await loading.catch(() => undefined)
  loading ??= tagsApi
    .list()
    .then((out) => {
      tags.value = out.tags
      loaded.value = true
    })
    .finally(() => (loading = null))
  await loading
}

/*
 * Saving an account's tags. Each change sends the whole list (tags/assign), so overlapping saves could land, or come
 * back, out of order: a quick on-off-on left a tag shown (or stored) wrong. Per account one save is on the way at a
 * time; clicks meanwhile only change what is wanted, and when the save is back the latest wanted list goes, until the
 * server has it. Only the last answer is shown; a failure shows what the server last confirmed.
 */
interface Saving {
  kind: TagKind
  /** What the user wants now (shown at once). */
  wanted: number[]
  /** What the server last confirmed. */
  confirmed: number[]
  running: boolean
  /** Shows a list on the account (the page's state: it outlives the dots, which a filter may unmount). */
  show: (ids: number[]) => void
  failed: () => void
}
const saving = new Map<string, Saving>()

const sameIds = (a: number[], b: number[]) => a.length === b.length && a.every((id) => b.includes(id))

/** The tags an account is being given (a save not done yet): a live refresh keeps these over its older copy. */
export function pendingTags(uuid: string): number[] | undefined {
  return saving.get(uuid)?.wanted
}

/**
 * Give an account a tag list: shown at once, saved in order (see above). `shown` is what the account shows now (the
 * server's list when no save is on the way). `show` puts a list on the account; `failed` tells the user.
 */
export function saveTags(kind: TagKind, uuid: string, shown: number[], wanted: number[], show: (ids: number[]) => void, failed: () => void): void {
  let s = saving.get(uuid)
  if (!s) {
    s = { kind, wanted: shown, confirmed: shown, running: false, show, failed }
    saving.set(uuid, s)
  }
  // the counts on the chips follow at once (set right from the server when the saving is over)
  const added = wanted.filter((id) => !s!.wanted.includes(id))
  const removed = s.wanted.filter((id) => !wanted.includes(id))
  tags.value = tags.value.map((tag) => ({ ...tag, count: Math.max(0, tag.count + (added.includes(tag.id) ? 1 : 0) - (removed.includes(tag.id) ? 1 : 0)) }))
  s.wanted = [...wanted]
  s.show = show
  s.failed = failed
  show(s.wanted)
  if (!s.running) void run(uuid, s)
}

async function run(uuid: string, s: Saving) {
  s.running = true
  try {
    while (!sameIds(s.wanted, s.confirmed)) {
      const sending = [...s.wanted]
      s.confirmed = await tagsApi.assign(s.kind, uuid, sending)
    }
    saving.delete(uuid)
    s.show(s.confirmed)
  } catch {
    saving.delete(uuid)
    s.show(s.confirmed)
    s.failed()
  } finally {
    s.running = false
    void load(true)
  }
}

export function useTags() {
  const { t, te } = useI18n()
  const byId = computed(() => new Map(tags.value.map((tag) => [tag.id, tag])))

  /** The default tags are translated; custom ones show as typed. */
  const label = (tag: Tag) => (tag.is_default && te(`tags.default.${tag.name}`) ? t(`tags.default.${tag.name}`) : tag.name)
  const color = (tag: Tag) => TAG_COLORS[tag.color] ?? TAG_COLORS.blue

  async function create(name: string, tagColor: TagColor): Promise<number> {
    const out = await tagsApi.create(name, tagColor)
    tags.value = out.tags
    return out.created_id
  }
  async function update(id: number, name: string, tagColor: TagColor) {
    tags.value = (await tagsApi.update(id, name, tagColor)).tags
  }
  async function remove(id: number) {
    tags.value = (await tagsApi.remove(id)).tags
  }
  return { tags, loaded, byId, load, label, color, create, update, remove }
}

/** Save the tags chosen in a form after the account was saved. Returns whether they were stored. */
export async function saveFormTags(kind: TagKind, uuid: string, wanted: number[], initial: number[]): Promise<boolean> {
  const same = wanted.length === initial.length && wanted.every((id) => initial.includes(id))
  if (same) return true
  try {
    await tagsApi.assign(kind, uuid, wanted)
    return true
  } catch {
    return false
  } finally {
    void load(true)
  }
}

/** The filter's "Tagged" option: anyone with at least one tag. */
export const ANY_TAG = 0
/** Not a tag: the "Pin" entry of the users page (filter: pinned users). */
export const PIN_TAG = -1
/** Not a tag: the "Note" entry of the users page (filter: users with a note). */
export const NOTE_TAG = -2

/** A row passes when it has any of the picked tags (nothing picked: everyone). */
export function matchesTags(ids: number[], picked: number[]): boolean {
  if (!picked.length) return true
  return picked.some((id) => (id === ANY_TAG ? ids.length > 0 : ids.includes(id)))
}
