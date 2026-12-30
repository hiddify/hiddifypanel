import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { useToast } from 'primevue/usetoast'
import { hasCapability, isChildPanel, isSuperAdmin, panelNotices, type PanelNotice } from '@/core/panelShell'
import { domainProblems, domainSaveWarnings, loadDomainProblems } from '@/shared/composables/useDomainNotices'
import { configHealthProblems, loadConfigHealth, problemKind } from '@/shared/composables/useConfigHealth'
import { loadNodeProblems, nodeProblems } from '@/shared/composables/useNodeNotices'
import { loadQuotaNotices, quotaNotices } from '@/shared/composables/useQuotaNotices'
import { loadPanelUpdate, panelUpdate } from '@/shared/composables/usePanelUpdate'

export type PanelNoticeSeverity = PanelNotice['severity']

export type { PanelNotice }

const DISMISSED_KEY = 'hiddify.notices.dismissed'
/** Notices already shown in the topbar's notification list: no red dot for them. */
const SEEN_KEY = 'hiddify.notices.seen'

/**
 * Stable per notice (not per position): its id, else a hash of its text. A notice whose text
 * changes (e.g. another domain) counts as new and shows again.
 */
export function noticeKey(notice: PanelNotice): string {
  if (notice.id) return `id:${notice.id}`
  const text = `${notice.severity}|${notice.summary}|${notice.detail ?? ''}`
  let hash = 0
  for (let i = 0; i < text.length; i++) hash = (Math.imul(31, hash) + text.charCodeAt(i)) | 0
  return `h:${(hash >>> 0).toString(36)}`
}

function readKeys(storageKey: string): Set<string> {
  try {
    const list = JSON.parse(localStorage.getItem(storageKey) || '[]')
    return new Set(Array.isArray(list) ? list.map(String) : [])
  } catch {
    return new Set()
  }
}

function saveKeys(storageKey: string, keys: Set<string>) {
  try {
    // Keep the list short: only the latest few hundred.
    localStorage.setItem(storageKey, JSON.stringify([...keys].slice(-300)))
  } catch {
    /* private mode: dismissed for this visit only */
  }
}

const escapeHtml = (text: string) => text.replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`)
/** Config health is looked at again this often (it runs every 6 hours, or on "Check now" from the dashboard) */
const HEALTH_REFRESH_MS = 10 * 60_000
/** An agent's quota notices (an admin above it raised or lowered its quotas) are looked at again this often */
const QUOTA_REFRESH_MS = 2 * 60_000

export function usePanelNotifications() {
  const toast = useToast()
  const { t, te, locale } = useI18n()

  /** Config health problems as notices: where it fails and what to look at (the dashboard card has the details). */
  const healthNotices = computed<PanelNotice[]>(() =>
    configHealthProblems.value.map(({ name, label, app, host }) => {
      const head = `<b>${escapeHtml(t('dashboard.health.title'))} · ${escapeHtml(label)}</b><br>`
      const where = t('dashboard.health.notice.where')
      if (app.error) {
        const kind = problemKind(app)
        return {
          id: `config-health:${name}:${kind}:${host}`,
          severity: 'error',
          summary: head + escapeHtml(t(`dashboard.health.problem.${kind}.title`, { host: host || '—' })),
          detail: `${escapeHtml(t(`dashboard.health.problem.${kind}.hint`, { host: host || '—' }))} ${escapeHtml(where)}`,
        }
      }
      // not the list's length: the panel keeps only the first 60 failed configs
      const failed = Math.max(app.total - app.ok, app.failed.length)
      return {
        // the number in the id: more (or fewer) failing configs is news again
        id: `config-health:${name}:failed:${failed}`,
        severity: 'warn',
        summary: head + escapeHtml(t('dashboard.health.notice.failed', { n: failed, total: app.total })),
        detail: escapeHtml(where),
      }
    }),
  )
  /** "2 hours ago" in the panel's language */
  function ago(at?: number): string {
    if (!at) return ''
    const minutes = Math.min(0, Math.round((at * 1000 - Date.now()) / 60_000))
    const rtf = new Intl.RelativeTimeFormat(locale.value, { numeric: 'auto' })
    if (minutes > -60) return rtf.format(minutes, 'minute')
    return minutes > -48 * 60 ? rtf.format(Math.round(minutes / 60), 'hour') : rtf.format(Math.round(minutes / 1440), 'day')
  }
  /** The Domains page's problems: certificates that do not work, and the warnings of the last saves. */
  const domainNotices = computed<PanelNotice[]>(() => {
    const head = (name: string) => `<b>${escapeHtml(t('domains.notice.title', { domain: name }))}</b><br>`
    const inDns = domainProblems.value.filter((p) => ['no_dns', 'elsewhere', 'dns_back'].includes(p.kind))
    const out: PanelNotice[] = inDns.map((p) => {
      if (p.kind === 'dns_back') {
        const text = t('domains.notice.back')
        return {
          id: `domains:${p.id}:back:${Math.round(p.since ?? 0)}`,
          severity: 'success',
          summary: head(p.domain) + escapeHtml(text),
          domain: { name: p.domain, icon: 'pi-check', state: text, when: ago(p.since), why: '', now: [], should: [], steps: [], after: t('domains.notice.back_hint') },
        }
      }
      const problem = t(`domains.dns.${p.kind}`)
      const why = `${t(`domains.notice.why_${p.kind}`)} ${t('domains.notice.effect')}`
      const steps = (p.kind === 'no_dns' ? [1, 2, 3] : [1, 2]).map((n) => t(`domains.notice.${p.kind}_${n}`))
      return {
        // when it began in the id: once per breakdown, and a domain that breaks again is news again
        id: `domains:${p.id}:dns:${Math.round(p.since ?? 0)}`,
        severity: 'error',
        summary: head(p.domain) + escapeHtml(problem),
        detail: escapeHtml(why),
        domain: {
          name: p.domain,
          icon: p.kind === 'no_dns' ? 'pi-times' : 'pi-directions-alt',
          state: problem,
          when: ago(p.since),
          why,
          now: (p.ips ?? []).slice(0, 2),
          should: (p.own_ips ?? []).slice(0, 2),
          steps,
          after: t('domains.notice.after'),
        },
      }
    })
    for (const p of domainProblems.value.filter((x) => !inDns.includes(x))) out.push({
      // the domain, the kind and the message in the id: a new failure is news again
      id: `domains:${p.id}:${p.kind}:${p.error.slice(0, 40)}`,
      severity: ['failed', 'expired', 'invalid'].includes(p.kind) ? 'error' : 'warn',
      summary: head(p.domain) + escapeHtml(t(`domains.notice.${p.kind}`)),
      detail: [p.error, t('domains.notice.where')].filter(Boolean).map(escapeHtml).join('<br>'),
    })
    for (const w of domainSaveWarnings.value) {
      out.push({ severity: 'warn', summary: `<b>${escapeHtml(t('domains.notice.saved'))}</b><br>${escapeHtml(w.text).replace(/\n/g, '<br>')}` })
    }
    return out
  })
  /** Nodes this panel cannot reach: which one, why, and what to do (the Nodes page has the details). */
  const nodeNotices = computed<PanelNotice[]>(() =>
    nodeProblems.value.map((p) => {
      const code = te(`nodes.contact.${p.code}.title`) ? p.code : 'unknown'
      return {
        // the node and the reason in the id: another reason is news again
        id: `nodes:${p.id}:${code}`,
        severity: 'error',
        summary: `<b>${escapeHtml(t('nodes.notice.title', { name: p.name }))}</b><br>${escapeHtml(t(`nodes.contact.${code}.title`))}`,
        detail: `${escapeHtml(t(`nodes.contact.${code}.fix`))}<br>${escapeHtml(t('nodes.notice.where'))}`,
      }
    }),
  )
  /** Changes to this agent's own quotas by an admin above it: what was given or taken, and what it has now. */
  const quotaChangeNotices = computed<PanelNotice[]>(() =>
    quotaNotices.value.map((q) => {
      const gb = q.key === 'max_total_usage_GB'
      const fmt = (v: number) => (gb ? Number(v.toFixed(2)).toLocaleString(locale.value) : Math.round(v).toLocaleString(locale.value))
      const by = q.by || '—'
      let line: string
      let up = true
      if (q.new === null) line = t(`notifications.quota.unlimited.${q.key}`, { by })
      else if (q.old === null) {
        // a limit where there was none: a cut
        up = false
        line = t(`notifications.quota.limited.${q.key}`, { by, total: fmt(q.new) })
      }
      else {
        up = q.new > q.old
        const n = Math.abs(q.new - q.old)
        line = t(`notifications.quota.${up ? 'up' : 'down'}.${q.key}`, { by, n: fmt(n) }, gb ? 2 : Math.round(n))
      }
      const now = q.new === null ? '' : escapeHtml(t(`notifications.quota.now.${q.key}`, { total: fmt(q.new) }))
      const when = escapeHtml(new Date(q.at).toLocaleString(locale.value, { dateStyle: 'medium', timeStyle: 'short' }))
      return {
        id: `quota:${q.id}`,
        severity: up ? 'success' : 'warn',
        summary: `<b>${escapeHtml(t('notifications.quota.title'))}</b><br>${escapeHtml(line)}`,
        detail: [now, when].filter(Boolean).join('<br>'),
      }
    }),
  )
  /** A newer panel release (the server looks once a day): which version, against this one */
  const updateNotices = computed<PanelNotice[]>(() => {
    const status = panelUpdate.value
    if (!status?.outdated || !status.latest) return []
    return [
      {
        // the version in the id: the next release is news again
        id: `panel-update:${status.latest}`,
        severity: 'update',
        summary: escapeHtml(t('notifications.update.title', { version: status.latest })),
        detail: escapeHtml(t('notifications.update.current', { version: status.current })),
        version: { latest: status.latest, current: status.current },
      },
    ]
  })
  const extra = computed(() => [...healthNotices.value, ...domainNotices.value, ...nodeNotices.value, ...quotaChangeNotices.value])
  // A new version on top, then errors: a config or a certificate that does not work matters more than the panel's advice
  const notices = computed(() => [...updateNotices.value, ...extra.value.filter((n) => n.severity === 'error'), ...panelNotices.value, ...extra.value.filter((n) => n.severity !== 'error')])
  let healthTimer = 0
  function refreshHealth() {
    // Config health is the super admin's, and a node's configs are tested by its parent panel; every admin has Domains
    if (isSuperAdmin.value && !isChildPanel.value) {
      void loadConfigHealth()
      void loadNodeProblems()
    }
    // the server answers from its daily look, so this asks GitHub at most once a day
    if (isSuperAdmin.value) void loadPanelUpdate()
    if (hasCapability('modify_domains')) void loadDomainProblems()
    healthTimer = window.setTimeout(refreshHealth, HEALTH_REFRESH_MS)
  }
  // Closed notices stay closed in this browser.
  const dismissed = ref<Set<string>>(readKeys(DISMISSED_KEY))
  const seen = ref<Set<string>>(readKeys(SEEN_KEY))
  const toasted = ref<Set<string>>(new Set())

  function dismiss(notice: PanelNotice) {
    dismissed.value = new Set(dismissed.value).add(noticeKey(notice))
    saveKeys(DISMISSED_KEY, dismissed.value)
  }

  const visibleNotices = computed(() => notices.value.filter((n) => !dismissed.value.has(noticeKey(n))))
  /** Not yet seen in the notification list: they light the red dot. A notice whose text changes is new again. */
  const unseenNotices = computed(() => visibleNotices.value.filter((n) => !seen.value.has(noticeKey(n))))
  const unseenCount = computed(() => unseenNotices.value.length)
  /** The bell's two dots: green for an unseen new version, red for anything else unseen */
  const unseenUpdate = computed(() => unseenNotices.value.some((n) => n.severity === 'update'))
  const unseenOther = computed(() => unseenNotices.value.some((n) => n.severity !== 'update'))

  function markAllSeen() {
    const next = new Set(seen.value)
    for (const n of visibleNotices.value) next.add(noticeKey(n))
    seen.value = next
    saveKeys(SEEN_KEY, next)
  }

  function showToasts(items: PanelNotice[] = notices.value) {
    for (const notice of items) {
      if (!notice.toast || dismissed.value.has(noticeKey(notice))) continue
      const key = noticeKey(notice)
      if (toasted.value.has(key)) continue
      toasted.value = new Set(toasted.value).add(key)
      toast.add({
        severity: notice.severity === 'update' ? 'success' : notice.severity,
        summary: notice.summary.replace(/<[^>]+>/g, ''),
        detail: notice.detail?.replace(/<[^>]+>/g, ''),
        life: 8000,
      })
    }
  }

  // Agents: their quota notices now, every few minutes and when the tab comes back
  let quotaTimer = 0
  function refreshQuota() {
    window.clearTimeout(quotaTimer)
    if (!isSuperAdmin.value) void loadQuotaNotices()
    quotaTimer = window.setTimeout(refreshQuota, QUOTA_REFRESH_MS)
  }
  function onVisible() {
    if (document.visibilityState !== 'visible') return
    refreshQuota()
    if (hasCapability('modify_domains')) void loadDomainProblems()
  }

  onMounted(() => {
    showToasts()
    refreshHealth()
    refreshQuota()
    document.addEventListener('visibilitychange', onVisible)
  })
  onBeforeUnmount(() => {
    window.clearTimeout(healthTimer)
    window.clearTimeout(quotaTimer)
    document.removeEventListener('visibilitychange', onVisible)
  })

  watch(notices, (items) => {
    showToasts(items)
  })

  return { notices, visibleNotices, unseenNotices, unseenCount, unseenUpdate, unseenOther, dismiss, markAllSeen, showToasts }
}
