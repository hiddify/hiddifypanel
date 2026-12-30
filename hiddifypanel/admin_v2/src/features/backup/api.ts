import { getHttp } from '@/core/api/client'
import type { StartedRun } from '@/features/apply/api'
import { saveBlob } from '@/shared/utils/save-file'

export interface PanelCounts {
  users: number
  admins: number
  domains: number
  custom_proxies: number
  nodes: number
}

export interface BackupSummary extends PanelCounts {
  settings: number
  /** A few of its domains, to recognise the panel it came from. */
  domain_names: string[]
  /** More domains than `domain_names` holds (it is bounded): a "…" follows them. */
  domain_names_more?: boolean
  /** Restoring its settings changes the admin link (it came from another panel). */
  admin_path_changes: boolean
  /** Made on another server (none of its own IPs is this server's). */
  other_server?: boolean
  /** Its nodes know their panel by another id: they refuse this panel unless it takes that id (keep_panel_id). */
  panel_id_differs?: boolean
  /** Its owner has another account than this panel's owner, who may take it over (replace_owner_admin). */
  owner_differs?: boolean
}

export interface BackupFile {
  name: string
  size: number
  /** ISO time it was made. */
  created: string
}

export interface BackupState {
  current: PanelCounts
  /** The server's automatic backups, newest first. */
  files: BackupFile[]
  telegram: { bot: boolean; connected: boolean }
  directory: string
  created?: string
}

export interface RestoreOptions {
  settings: boolean
  users: boolean
  domains: boolean
  /** The nodes (child panels) and their own domains, settings and proxies; off: only the main panel's are restored. */
  nodes: boolean
  /** The owner of this panel takes the backup owner's GUID (admin links of the old panel keep working). */
  replace_owner_admin: boolean
  /** This panel takes the backup panel's ID, so the backup's nodes keep working with it (only with nodes). */
  keep_panel_id: boolean
}

/** Where a restore comes from: a file picked in the browser, or one of the server's backups. */
export type RestoreSource = { kind: 'upload'; name: string; size: number; data: unknown } | { kind: 'server'; name: string; size: number }

/** (In the installed iPhone app the backup goes to the share sheet: see save-file.ts.) */
function save(blob: Blob, filename: string) {
  void saveBlob(blob, filename)
}

function filenameFrom(disposition: string | undefined, fallback: string): string {
  const m = /filename="?([^";]+)"?/.exec(disposition ?? '')
  return m?.[1] ?? fallback
}

/** gzip in the browser when it can (the admin path accepts uploads up to 10 MB). */
async function gzipped(text: string): Promise<Blob | null> {
  if (typeof CompressionStream === 'undefined') return null
  const stream = new Blob([text]).stream().pipeThrough(new CompressionStream('gzip'))
  return new Response(stream).blob()
}

async function postRestore<T>(body: Record<string, unknown>): Promise<T> {
  const text = JSON.stringify(body)
  const zipped = text.length > 256 * 1024 ? await gzipped(text) : null
  const { data } = zipped
    ? await getHttp().post<T>('backup/restore/', zipped, { headers: { 'Content-Type': 'application/gzip' }, timeout: 180_000 })
    : await getHttp().post<T>('backup/restore/', body, { timeout: 180_000 })
  return data
}

function sourceBody(source: RestoreSource): Record<string, unknown> {
  return source.kind === 'server' ? { file: source.name } : { data: source.data }
}

export const backupApi = {
  async state(): Promise<BackupState> {
    const { data } = await getHttp().get<BackupState>('backup/')
    return data
  },
  async download(): Promise<void> {
    const res = await getHttp().get<Blob>('backup/download/', { responseType: 'blob', timeout: 180_000, noRetry: true })
    save(res.data, filenameFrom(res.headers['content-disposition'] as string | undefined, 'hiddify-backup.json'))
  },
  async createOnServer(): Promise<BackupState> {
    const { data } = await getHttp().post<BackupState>('backup/files/', {}, { timeout: 180_000 })
    return data
  },
  /** A backup sent to my Telegram by the panel's bot; nothing is kept on the server. */
  async sendToTelegram(): Promise<{ sent: string }> {
    const { data } = await getHttp().post<{ sent: string }>('backup/telegram/', {}, { timeout: 180_000 })
    return data
  },
  async downloadFile(name: string): Promise<void> {
    const res = await getHttp().get<Blob>(`backup/files/${encodeURIComponent(name)}/`, { responseType: 'blob', timeout: 180_000, noRetry: true })
    save(res.data, `hiddify-${name}`)
  },
  async removeFile(name: string): Promise<BackupState> {
    const { data } = await getHttp().delete<BackupState>(`backup/files/${encodeURIComponent(name)}/`)
    return data
  },
  /** What a backup holds (checked by the server). */
  async summary(source: RestoreSource): Promise<BackupSummary> {
    if (source.kind === 'server') {
      const { data } = await getHttp().get<BackupSummary>(`backup/files/${encodeURIComponent(source.name)}/`, { params: { summary: 1 } })
      return data
    }
    return (await postRestore<{ summary: BackupSummary }>({ ...sourceBody(source), dry_run: true })).summary
  },
  /** Prepares the restore: `token` is used once by `run`. */
  async prepare(source: RestoreSource, options: RestoreOptions): Promise<{ token: string; summary: BackupSummary }> {
    return postRestore({ ...sourceBody(source), ...options })
  },
  /** Restores, then starts the panel's reinstall (as on the Apply page); follow `log` with the run panel. */
  async run(token: string): Promise<StartedRun> {
    const { data } = await getHttp().post<StartedRun>('backup/restore/run/', { token }, { timeout: 600_000 })
    return data
  },
}

export function formatSize(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(0)} KB`
  return `${(bytes / 1024 / 1024).toFixed(1)} MB`
}
