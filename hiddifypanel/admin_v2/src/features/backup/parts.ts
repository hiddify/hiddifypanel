import type { BackupGlyphName } from '@/features/backup/components/BackupGlyph.vue'

/** The parts of a backup that are counted (the Make a Backup card, and what a backup to restore holds). */
export type CountKey = 'users' | 'admins' | 'domains' | 'custom_proxies' | 'nodes' | 'settings'

/**
 * Each part's glyph and colour, the same everywhere on the Backup page: the icon and its badge in `color`, the label
 * in `text`, a darker shade of it that stays readable (4.5:1) on the light page.
 */
export const COUNT_LOOK: Record<CountKey, { glyph: BackupGlyphName; color: string; text: string }> = {
  users: { glyph: 'users', color: '#3b82f6', text: '#1d4ed8' },
  admins: { glyph: 'admin', color: '#8b5cf6', text: '#6d28d9' },
  domains: { glyph: 'globe', color: '#10b981', text: '#047857' },
  custom_proxies: { glyph: 'proxies', color: '#f59e0b', text: '#92400e' },
  nodes: { glyph: 'server', color: '#ec4899', text: '#be185d' },
  settings: { glyph: 'gear', color: '#64748b', text: '#475569' },
}

/** The counts to show, in this order: users always, the others when there are some. */
export function countsOf(n: Partial<Record<CountKey, number>>, keys: CountKey[]): { key: CountKey; n: number }[] {
  return keys.map((key) => ({ key, n: n[key] ?? 0 })).filter((c) => c.n > 0 || c.key === 'users')
}
