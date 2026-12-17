<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import Button from 'primevue/button'
import Dialog from 'primevue/dialog'
import InputNumber from 'primevue/inputnumber'
import InputText from 'primevue/inputtext'
import Message from 'primevue/message'
import Textarea from 'primevue/textarea'
import ToggleSwitch from 'primevue/toggleswitch'
import TreeSelect from 'primevue/treeselect'
import type { TreeNode } from 'primevue/treenode'
import { apiErrorMessage } from '@/core/api/client'
import { isSuperAdmin } from '@/core/panelShell'
import NumberStepper from '@/shared/components/NumberStepper.vue'
import TrafficInput from '@/shared/components/TrafficInput.vue'
import { trafficText } from '@/shared/utils/traffic-unit'
import AdditionalConfigsEditor from '@/shared/components/AdditionalConfigsEditor.vue'
import DefaultOutboundSelect from '@/features/admins/components/DefaultOutboundSelect.vue'
import { cleanConfigRows, configRowProblem, type AdditionalConfig } from '@/shared/utils/additional-configs'
import ResetModePicker from '@/features/users/components/package/ResetModePicker.vue'
import { relativeDays, sizeText } from '@/features/users/format'
import type { UserMode } from '@/features/users/api'
import { ALIAS_MIN, aliasProblem } from '@/shared/utils/password-strength'
import {
  ADMIN_CAPABILITIES,
  CAPABILITY_ICON,
  CAPABILITY_COLOR,
  adminsApi,
  type AdminCapabilities,
  type AdminCredentials,
  type AdminLimits,
  type AdminPayload,
  type AdminRow,
  type AdminsTree,
} from '@/features/admins/api'

const UUID_RE = /^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i
const DEFAULT_LIMIT = 100

/** `admin`: the one being edited; null creates a new agent. */
const props = defineProps<{ admin: AdminRow | null; tree: AdminsTree | null }>()
const visible = defineModel<boolean>('visible', { required: true })
const emit = defineEmits<{
  created: [name: string, credentials: AdminCredentials]
  saved: [name: string]
  resetPassword: [admin: AdminRow]
}>()

const { t, locale } = useI18n()

const name = ref('')
const alias = ref('')
const aliasError = computed(() => {
  const problem = aliasProblem(alias.value)
  return problem ? t(`account.aliasProblem.${problem}`, { n: ALIAS_MIN }) : null
})
const comment = ref('')
const telegramId = ref<number | null>(null)
const uuid = ref('')
const emptyCapabilities = (): AdminCapabilities => Object.fromEntries(ADMIN_CAPABILITIES.map((k) => [k, false])) as AdminCapabilities
const capabilities = ref<AdminCapabilities>(emptyCapabilities())
const parent = ref<Record<string, boolean>>({})
const limits = ref<{ max_users: number | null; max_active_users: number | null; max_online_users: number | null; max_total_usage_GB: number | null }>({
  max_users: DEFAULT_LIMIT,
  max_active_users: DEFAULT_LIMIT,
  max_online_users: null,
  max_total_usage_GB: null,
})
/** When the admin's traffic counter goes back to zero; resetUsage: set it to zero on save. */
const usageMode = ref<UserMode>('no_reset')
const resetUsage = ref(false)
const usedGb = computed(() => (resetUsage.value ? 0 : props.admin?.stats.usage_GB ?? 0))
const nextReset = computed(() =>
  usageMode.value !== 'no_reset' && usageMode.value === props.admin?.usage_mode && props.admin.days_to_reset != null ? props.admin.days_to_reset : null,
)
const showAdvanced = ref(false)
const showCapabilities = ref(false)
const touched = ref(false)
const busy = ref(false)
const error = ref<string | null>(null)

const CAP_ICON = CAPABILITY_ICON
const CAP_COLOR = CAPABILITY_COLOR

const editing = computed(() => props.admin !== null)
const targetIsSuper = computed(() => props.admin?.mode === 'super_admin')
/** The signed-in admin's own limits cap what it can give (null: super admin, no cap). */
const myLimits = computed<AdminLimits | null>(() => props.tree?.my_limits ?? null)
const myCapabilities = computed<AdminCapabilities>(() => props.tree?.my_capabilities ?? emptyCapabilities())
const grantableCapabilities = computed(() => ADMIN_CAPABILITIES.filter((key) => myCapabilities.value[key]))
const enabledCapabilities = computed(() => grantableCapabilities.value.filter((key) => capabilities.value[key]))
const canSetOutbound = computed(() => Boolean(myCapabilities.value.override_preferred_outbound))
const canSetConfigs = computed(() => Boolean(myCapabilities.value.add_extra_sublinks))

function randomUuid(): string {
  // Non-secure contexts (plain http) have no randomUUID.
  if (typeof crypto.randomUUID === 'function') return crypto.randomUUID()
  const bytes = crypto.getRandomValues(new Uint8Array(16))
  bytes[6] = (bytes[6]! & 0x0f) | 0x40
  bytes[8] = (bytes[8]! & 0x3f) | 0x80
  const hex = Array.from(bytes, (b) => b.toString(16).padStart(2, '0')).join('')
  return `${hex.slice(0, 8)}-${hex.slice(8, 12)}-${hex.slice(12, 16)}-${hex.slice(16, 20)}-${hex.slice(20)}`
}

/** Admins that can hold sub-admins, as a tree; the edited admin and its branch are left out (no cycles). */
const parentOptions = computed<TreeNode[]>(() => {
  const rows = props.tree?.admins ?? []
  const excluded = new Set<string>()
  if (props.admin) {
    const stack = [props.admin.uuid]
    while (stack.length) {
      const id = stack.pop()!
      excluded.add(id)
      rows.filter((row) => row.parent_uuid === id).forEach((row) => stack.push(row.uuid))
    }
  }
  const build = (parentUuid: string | null): TreeNode[] =>
    rows
      .filter((row) => row.parent_uuid === parentUuid && !excluded.has(row.uuid))
      .map((row) => {
        const children = build(row.uuid)
        const eligible = row.is_me || row.mode === 'super_admin' || row.capabilities?.add_sub_admins || row.can_add_admin
        return {
          key: row.uuid,
          label: row.is_me ? `${row.name} (${t('admins.you')})` : row.name,
          icon: row.mode === 'super_admin' ? 'pi pi-crown' : 'pi pi-user',
          selectable: eligible,
          styleClass: eligible ? undefined : 'admin-form__node--muted',
          children,
        }
      })
      // Keep ineligible admins only as a path to eligible ones below them.
      .filter((node) => node.selectable || (node.children?.length ?? 0) > 0)
  return build(null)
})

const parentName = computed(() => {
  const key = Object.keys(parent.value)[0]
  const row = props.tree?.admins.find((a) => a.uuid === key)
  return row ? (row.is_me ? t('admins.you') : row.name) : ''
})

const expandedParents = computed(() => Object.fromEntries((props.tree?.admins ?? []).map((row) => [row.uuid, true])))

watch(visible, (open) => {
  if (!open) return
  const admin = props.admin
  touched.value = false
  busy.value = false
  error.value = null
  showAdvanced.value = false
  // A new agent: its permissions are the first thing to choose
  showCapabilities.value = !admin
  usageMode.value = admin?.usage_mode ?? 'no_reset'
  resetUsage.value = false
  name.value = admin?.name ?? ''
  alias.value = admin?.alias ?? ''
  comment.value = admin?.comment ?? ''
  telegramId.value = admin?.telegram_id ?? null
  uuid.value = admin?.uuid ?? randomUuid()
  configs.value = (admin?.additional_configs ?? []).map((row) => [...row] as AdditionalConfig)
  defaultOutbound.value = admin?.default_outbound ?? null
  // New admins start with no permissions; edits keep what they already have.
  capabilities.value = admin
    ? { ...emptyCapabilities(), ...(admin.capabilities ?? {}), add_sub_admins: admin.capabilities?.add_sub_admins ?? admin.can_add_admin ?? false }
    : emptyCapabilities()
  parent.value = { [admin?.parent_uuid ?? props.tree?.me_uuid ?? '']: true }
  const mine = myLimits.value
  limits.value = admin?.limits
    ? { ...admin.limits }
    : {
        // Quotas leave the parent's at once: a new sub-admin starts within what the parent has left
        max_users: Math.min(DEFAULT_LIMIT, room('max_users') ?? DEFAULT_LIMIT),
        max_active_users: Math.min(DEFAULT_LIMIT, room('max_active_users') ?? DEFAULT_LIMIT),
        max_online_users: mine?.max_online_users ?? null,
        // Under a limited parent it can not be unlimited: it starts with what is left
        max_total_usage_GB: room('max_total_usage_GB'),
      }
})

/** The parent picked in the form (its row: its quotas and what it has left). */
const parentRow = computed(() => props.tree?.admins.find((row) => row.uuid === Object.keys(parent.value)[0]) ?? null)
const QUOTA_KEYS = ['max_users', 'max_active_users', 'max_total_usage_GB'] as const
type QuotaField = (typeof QUOTA_KEYS)[number]
/** The most this admin can get of a quota: what the parent has left, plus what it already has there (null: no cap). */
function room(key: QuotaField): number | null {
  const left = parentRow.value?.stats.quota_left?.[key]
  if (left == null) return null
  // What it already takes there: its limit (or, with none of its own, what it uses)
  const own = props.admin?.limits
  const already =
    props.admin && props.admin.parent_uuid === parentRow.value?.uuid
      ? key === 'max_total_usage_GB' && own?.unlimited_gift
        ? (own.unlimited_share_GB ?? 0) // unlimited as the super admin's gift: the parent pays only its share
        : (own?.[key] || props.admin.stats.quota_used?.[key] || 0)
      : 0
  return Math.max(0, Math.round((left + already) * 100) / 100)
}
/** The least an existing admin can get of a quota: what it already uses (its users and its sub-admins' quotas). */
function quotaFloor(key: QuotaField): number {
  return props.admin?.stats.quota_used?.[key] ?? 0
}

const nameError = computed(() => touched.value && !name.value.trim())
const uuidError = computed(() => !editing.value && !UUID_RE.test(uuid.value.trim()))

const limitFields = computed(() =>
  (
    [
      { key: 'max_active_users', icon: 'pi pi-bolt', optional: false, suffix: '' },
      { key: 'max_users', icon: 'pi pi-users', optional: false, suffix: '' },
      { key: 'max_total_usage_GB', icon: 'pi pi-arrow-right-arrow-left', optional: true, suffix: '' },
    ] as const
  ).map((field) => {
    const quota = (QUOTA_KEYS as readonly string[]).includes(field.key)
    const mine = quota ? room(field.key as QuotaField) : (myLimits.value?.[field.key] ?? null)
    // the super admin may set a quota below what is in use (its gift): no floor for it, in every field and button
    const least = quota && !isSuperAdmin.value ? quotaFloor(field.key as QuotaField) : 0
    const value = limits.value[field.key]
    // The super admin has no limits (what it gives is its gift); an agent unlimited as its gift stays saveable as it is
    const keptUnlimited =
      field.key === 'max_total_usage_GB' && value === null && !!props.admin?.limits?.unlimited_gift && props.admin?.parent_uuid === parentRow.value?.uuid
    const tooHigh = !isSuperAdmin.value && !keptUnlimited && mine !== null && (value === null ? field.optional : value > mine + 1e-9)
    const tooLow = !isSuperAdmin.value && value !== null && least > 0 && value + 1e-9 < least
    const missing = !field.optional && value === null
    return { ...field, mine, least, tooLow, invalid: tooHigh || tooLow || missing }
  }),
)
const configs = ref<AdditionalConfig[]>([])
const defaultOutbound = ref<number | null>(null)

const limitsInvalid = computed(() => !targetIsSuper.value && limitFields.value.some((field) => field.invalid))

async function submit() {
  touched.value = true
  const configsInvalid = canSetConfigs.value && configs.value.some((c) => configRowProblem(c))
  if (configsInvalid) showAdvanced.value = true
  if (!name.value.trim() || uuidError.value || limitsInvalid.value || configsInvalid || aliasError.value || busy.value) return
  busy.value = true
  error.value = null
  const payload: AdminPayload = {
    name: name.value.trim(),
    comment: comment.value.trim(),
    telegram_id: telegramId.value || null,
    can_add_admin: capabilities.value.add_sub_admins,
    capabilities: { ...capabilities.value },
    parent_uuid: Object.keys(parent.value)[0] || undefined,
  }
  if (canSetConfigs.value) payload.additional_configs = cleanConfigRows(configs.value)
  if (canSetOutbound.value) payload.default_outbound = defaultOutbound.value
  if (!targetIsSuper.value) payload.alias = alias.value.trim().toLowerCase()
  if (!targetIsSuper.value) {
    payload.max_users = limits.value.max_users ?? DEFAULT_LIMIT
    payload.max_active_users = limits.value.max_active_users ?? DEFAULT_LIMIT
    // Max Online Users is no longer in the form (never enforced): an edit leaves it as it is; a new admin gets what
    // it always got, the creator's own (the server refuses no limit under a creator that has one)
    if (!props.admin) payload.max_online_users = limits.value.max_online_users ?? 0
    payload.max_total_usage_GB = limits.value.max_total_usage_GB ?? 0
    payload.usage_mode = usageMode.value
    if (resetUsage.value) payload.reset_usage = true
  }
  try {
    if (props.admin) {
      await adminsApi.update(props.admin.uuid, payload)
      emit('saved', payload.name!)
    } else {
      const res = await adminsApi.create({ ...payload, uuid: uuid.value.trim().toLowerCase() })
      emit('created', res.name, { password: res.password, admin_link: res.admin_link })
    }
    visible.value = false
  } catch (err) {
    error.value = apiErrorMessage(err)
  } finally {
    busy.value = false
  }
}
</script>

<template>
  <Dialog
    v-model:visible="visible"
    modal
    :closable="!busy"
    :style="{ width: 'min(40rem, calc(100vw - 2rem))' }"
    :breakpoints="{ '640px': 'calc(100vw - 1rem)' }"
    :pt="{ root: { class: 'ios-sheet' }, mask: { class: 'ios-sheet-mask' }, header: { class: 'ios-sheet__header' }, content: { class: 'admin-form__content ios-sheet__content' } }"
  >
    <template #header>
      <div class="admin-form__title">
        <span class="admin-form__title-icon"><i class="pi" :class="editing ? 'pi-user-edit' : 'pi-user-plus'" /></span>
        <div class="min-w-0">
          <div class="admin-form__title-text">{{ editing ? t('admins.form.editTitle', { name: admin?.name }) : t('admins.form.createTitle') }}</div>
          <div class="admin-form__subtitle">{{ editing ? t('admins.form.editSubtitle') : t('admins.form.createSubtitle') }}</div>
        </div>
      </div>
    </template>

    <form class="admin-form" @submit.prevent="submit">
      <!-- Who -->
      <section class="admin-form__section">
        <div class="ios-card">
        <div class="admin-form__field">
          <label for="admin-name" class="font-medium">{{ t('admins.form.name') }}</label>
          <InputText id="admin-name" v-model="name" autofocus maxlength="512" :invalid="nameError" :disabled="busy" :placeholder="t('admins.form.namePlaceholder')" />
          <small v-if="nameError" class="admin-form__error">{{ t('admins.form.nameRequired') }}</small>
        </div>
        <!-- Optional sign-in username (never for super admins) -->
        <div v-if="!targetIsSuper" class="admin-form__field">
          <label for="admin-alias" class="font-medium">
            {{ t('admins.form.alias') }} <span class="text-muted-color font-normal">({{ t('admins.form.optional') }})</span>
          </label>
          <InputText
            id="admin-alias"
            v-model="alias"
            dir="ltr"
            autocomplete="off"
            autocapitalize="none"
            spellcheck="false"
            maxlength="64"
            :invalid="!!aliasError"
            :disabled="busy"
            :placeholder="t('account.aliasPlaceholder')"
          />
          <small :class="aliasError ? 'admin-form__error' : 'text-muted-color'">{{ aliasError ?? t('admins.form.aliasHint') }}</small>
        </div>
        <div class="admin-form__field">
          <label for="admin-note" class="font-medium">
            {{ t('admins.form.note') }} <span class="text-muted-color font-normal">({{ t('admins.form.optional') }})</span>
          </label>
          <Textarea id="admin-note" v-model="comment" rows="2" auto-resize maxlength="512" :disabled="busy" :placeholder="t('admins.form.notePlaceholder')" />
        </div>
        </div>
      </section>

      <!-- Permissions: collapsed summary; expand to edit (only what the signed-in admin may grant) -->
      <section v-if="grantableCapabilities.length" class="admin-form__section">
        <div class="admin-caps" :class="{ 'admin-caps--open': showCapabilities }">
          <button
            type="button"
            class="admin-caps__summary"
            :aria-expanded="showCapabilities"
            :aria-label="t('admins.form.capabilitiesEdit')"
            :disabled="busy"
            @click="showCapabilities = !showCapabilities"
          >
            <span class="admin-caps__badge" aria-hidden="true"><i class="pi pi-shield" /></span>
            <span class="admin-caps__summary-body">
              <span class="admin-caps__title">{{ t('admins.form.capabilities') }}</span>
              <span v-if="enabledCapabilities.length" class="admin-caps__chips">
                <span v-for="key in enabledCapabilities" :key="key" class="admin-caps__chip" :style="{ '--cap': CAP_COLOR[key] }">
                  <i class="pi" :class="CAP_ICON[key]" />{{ t(`admins.capability.${key}`) }}
                </span>
              </span>
              <span v-else class="admin-caps__empty">{{ t('admins.form.capabilitiesNone') }}</span>
            </span>
            <span class="admin-caps__meta">
              <span class="admin-caps__count">{{ t('admins.form.capabilitiesCount', { n: enabledCapabilities.length }, enabledCapabilities.length) }}</span>
              <i class="pi pi-angle-down admin-caps__caret" :class="{ 'admin-caps__caret--open': showCapabilities }" />
            </span>
          </button>
          <Transition name="ios-fold">
          <div v-if="showCapabilities" class="admin-caps__panel">
            <p class="admin-caps__hint">{{ t('admins.form.capabilitiesHint') }}</p>
            <label
              v-for="key in grantableCapabilities"
              :key="key"
              class="admin-caps__row"
              :class="{ 'admin-caps__row--on': capabilities[key] }"
              :style="{ '--cap': CAP_COLOR[key] }"
              :for="`admin-cap-${key}`"
            >
              <span class="admin-caps__row-icon" aria-hidden="true"><i class="pi" :class="CAP_ICON[key]" /></span>
              <span class="admin-caps__row-text">
                <span class="admin-caps__row-label">{{ t(`admins.capability.${key}`) }}</span>
                <small>{{ t(`admins.capabilityHint.${key}`) }}</small>
              </span>
              <ToggleSwitch v-model="capabilities[key]" :input-id="`admin-cap-${key}`" :disabled="busy" @click.stop />
            </label>
            <Button
              type="button"
              class="admin-caps__done"
              size="small"
              :label="t('admins.form.capabilitiesDone')"
              icon="pi pi-check"
              :disabled="busy"
              @click="showCapabilities = false"
            />
          </div>
          </Transition>
        </div>
      </section>

      <!-- Limits -->
      <section class="admin-form__section">
        <h4 class="admin-form__heading"><i class="pi pi-gauge" />{{ t('admins.form.limits') }}</h4>
        <Message v-if="targetIsSuper" severity="info" :closable="false" size="small">{{ t('admins.form.superNoLimits') }}</Message>
        <template v-else>
          <p class="admin-form__hint">{{ t('admins.form.limitsHint') }}</p>
          <div class="ios-card">
          <div class="admin-form__limits">
            <div v-for="field in limitFields" :key="field.key" class="admin-form__field" :class="{ 'admin-form__field--wide': field.key === 'max_total_usage_GB' }">
              <label :for="`admin-${field.key}`" class="admin-form__limit-label"><i :class="field.icon" />{{ t(`admins.limit.${field.key}`) }}</label>
              <!-- the traffic: GB or TB, the unit following the number (TrafficInput); the value stays in GB -->
              <TrafficInput
                v-if="field.key === 'max_total_usage_GB'"
                v-model="limits[field.key]"
                :input-id="`admin-${field.key}`"
                :min="field.least || 0"
                :max="field.mine ?? undefined"
                :placeholder="t('admins.form.noLimit')"
                :invalid="field.invalid"
                :disabled="busy"
                :clamp-on-blur="false"
              />
              <NumberStepper
                v-else
                v-model="limits[field.key]"
                :input-id="`admin-${field.key}`"
                :min="field.least || 0"
                :max="field.mine ?? undefined"
                :suffix="field.suffix"
                :placeholder="field.optional ? t('admins.form.noLimit') : ''"
                :clamp-on-blur="false"
                :invalid="field.invalid"
                :disabled="busy"
              />
              <!-- below what its users already use: shown, not silently raised (typing 1 used to become 203 on leaving) -->
              <small v-if="field.tooLow" class="admin-form__error">{{
                t('admins.form.atLeast', { min: field.key === 'max_total_usage_GB' ? trafficText(field.least, locale, 'ceil') : field.least })
              }}</small>
              <small v-else-if="field.mine !== null" class="text-muted-color" :class="{ 'admin-form__error': field.invalid }">{{ t('admins.form.upTo', { max: field.key === 'max_total_usage_GB' ? trafficText(field.mine, locale, 'floor') : field.mine }) }}</small>
              <small v-else-if="field.optional" class="text-muted-color">{{ t('admins.form.emptyNoLimit') }}</small>
            </div>
          </div>
          <!-- Traffic used by this admin's users (and its sub-admins' users): can be reset, and resets on a period -->
          <div v-if="editing" class="admin-used" :class="{ 'admin-used--reset': resetUsage }">
            <span class="admin-used__label">{{ t('admins.form.used') }}</span>
            <b class="admin-used__value" dir="ltr">{{ sizeText(usedGb, locale) }}</b>
            <button
              type="button"
              class="admin-used__reset"
              :disabled="busy || (!resetUsage && !admin?.stats.usage_GB)"
              v-tooltip.top="resetUsage ? t('users.form.resetUsagePending') : t('users.form.resetUsage')"
              :aria-label="resetUsage ? t('users.form.undo') : t('users.form.resetUsage')"
              @click="resetUsage = !resetUsage"
            >
              <i class="pi" :class="resetUsage ? 'pi-undo' : 'pi-refresh'" />
              <span>{{ resetUsage ? t('users.form.undo') : t('users.form.reset') }}</span>
            </button>
          </div>
          <small v-if="resetUsage" class="admin-used__pending"><i class="pi pi-clock" />{{ t('users.form.resetUsagePending') }}</small>
          <ResetModePicker
            v-model="usageMode"
            hint-key="admins.modeHint"
            :disabled="busy"
            :after="nextReset !== null ? t('users.form.nextReset', { when: relativeDays(nextReset, locale) }) : null"
          />
          </div>
        </template>
      </section>

      <!-- Advanced: where the admin sits in the tree, and its UUID -->
      <section class="admin-form__section">
        <div class="ios-card ios-card--flush">
        <button type="button" class="admin-form__toggle" :aria-expanded="showAdvanced" @click="showAdvanced = !showAdvanced">
          <i class="pi pi-sliders-h" />
          <span class="flex-1">{{ t('admins.form.advanced') }}</span>
          <span v-if="!showAdvanced && parentName" class="admin-form__toggle-hint">
            {{ t('admins.form.advancedHint', { name: parentName }) }}<template v-if="configs.length"> · {{ t('admins.form.configsCount', { n: configs.length }, configs.length) }}</template>
          </span>
          <i class="pi pi-angle-down admin-form__caret" :class="{ 'admin-form__caret--open': showAdvanced }" />
        </button>
        <Transition name="ios-fold">
        <div v-if="showAdvanced" class="admin-form__advanced">
        <div class="admin-form__field">
          <label for="admin-parent" class="font-medium">{{ t('admins.form.parent') }}</label>
          <TreeSelect
            v-model="parent"
            input-id="admin-parent"
            :options="parentOptions"
            :expanded-keys="expandedParents"
            selection-mode="single"
            filter
            filter-mode="lenient"
            :disabled="busy"
            class="w-full"
          />
          <small class="text-muted-color">{{ t('admins.form.parentHint') }}</small>
        </div>
        <div v-if="!editing" class="admin-form__field">
          <label for="admin-uuid" class="font-medium">UUID</label>
          <div class="flex gap-2">
            <InputText id="admin-uuid" v-model="uuid" dir="ltr" class="flex-1 min-w-0 font-mono text-sm" :invalid="uuidError" :disabled="busy" spellcheck="false" />
            <Button type="button" icon="pi pi-refresh" severity="secondary" outlined :aria-label="t('admins.form.newUuid')" v-tooltip.top="t('admins.form.newUuid')" @click="uuid = randomUuid()" />
          </div>
          <small :class="uuidError ? 'admin-form__error' : 'text-muted-color'">{{ uuidError ? t('admins.form.uuidInvalid') : t('admins.form.uuidHint') }}</small>
        </div>
        <!-- Where this admin's users (and its sub-admins' users) leave through, unless they choose -->
        <div v-if="canSetOutbound && (tree?.outbounds.length ?? 0) > 0" class="admin-form__field">
          <label for="admin-outbound" class="admin-form__limit-label"><i class="pi pi-directions" />{{ t('admins.form.outbound') }}</label>
          <DefaultOutboundSelect v-model="defaultOutbound" :outbounds="tree?.outbounds ?? []" :inherited="admin?.inherited_outbound ?? null" :disabled="busy" input-id="admin-outbound" />
          <small class="text-muted-color">{{ t('admins.form.outboundHint') }}</small>
        </div>
        <!-- Configs every user of this admin (and of its sub-admins) gets -->
        <div v-if="canSetConfigs" class="admin-form__field">
          <span class="admin-form__limit-label"><i class="pi pi-paperclip" />{{ t('admins.form.configs') }}<span v-if="configs.length" class="admin-form__count">{{ configs.length }}</span></span>
          <small class="text-muted-color">{{ t('admins.form.configsHint') }}</small>
          <AdditionalConfigsEditor v-model="configs" :disabled="busy" :show-errors="touched" />
        </div>
        <div class="admin-form__field">
          <label for="admin-tg" class="font-medium">{{ t('users.form.telegram') }} <span class="text-muted-color font-normal">({{ t('users.form.optional') }})</span></label>
          <InputNumber v-model="telegramId" input-id="admin-tg" :use-grouping="false" :min="0" :disabled="busy" fluid />
        </div>
        </div>
        </Transition>
        </div>
      </section>

      <Message v-if="!editing" severity="secondary" :closable="false" size="small" icon="pi pi-key">{{ t('admins.form.passwordInfo') }}</Message>
      <Message v-if="error" severity="error" :closable="false"><span class="whitespace-pre-line">{{ error }}</span></Message>

      <!-- Out of the sticky button row: it stays one row on a phone, and this one is not an everyday action -->
      <div v-if="admin" class="admin-form__reset-row">
        <Button
          type="button"
          icon="pi pi-key"
          :label="t('admins.resetPassword')"
          severity="warn"
          outlined
          :disabled="busy"
          class="admin-form__reset"
          @click="emit('resetPassword', admin)"
        />
      </div>
      <div class="admin-form__actions">
        <Button type="button" :label="t('common.cancel')" severity="secondary" text :disabled="busy" @click="visible = false" />
        <Button type="submit" :icon="editing ? 'pi pi-check' : 'pi pi-user-plus'" :label="editing ? t('common.save') : t('admins.form.create')" :loading="busy" :disabled="limitsInvalid || uuidError" />
      </div>
    </form>
  </Dialog>
</template>

<style scoped>
/* An iOS 27 sheet: the grouped background, white (dark: elevated) rounded cards, section headers and footnotes outside
   the cards, filled fields without borders, green switches, Apple's blue, a frosted bar for the buttons. The colours
   are the iOS system ones (--ios-*, set on the sheet below, light and dark). */
.admin-form__title {
  display: flex;
  align-items: center;
  gap: 0.85rem;
  min-width: 0;
}
/* like an app icon: a gradient tile, a white glyph */
.admin-form__title-icon {
  flex-shrink: 0;
  width: 2.75rem;
  height: 2.75rem;
  border-radius: 13px;
  display: grid;
  place-items: center;
  font-size: 1.15rem;
  color: #fff;
  background: linear-gradient(160deg, #5ac8fa, var(--ios-blue) 70%);
  box-shadow:
    inset 0 1px 0 rgba(255, 255, 255, 0.25),
    0 6px 16px -8px color-mix(in srgb, var(--ios-blue) 80%, transparent);
}
.admin-form__title-text {
  font-size: 1.3rem;
  font-weight: 700;
  letter-spacing: -0.022em;
  line-height: 1.2;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.admin-form__subtitle {
  margin-top: 0.1rem;
  font-size: 0.82rem;
  color: var(--ios-label-2);
}
.admin-form {
  display: flex;
  flex-direction: column;
  gap: 1.35rem;
}
.admin-form__section {
  display: flex;
  flex-direction: column;
  gap: 0.45rem;
}
/* section header, outside its card: small, uppercase, grey */
.admin-form__heading {
  display: flex;
  align-items: center;
  gap: 0.45rem;
  margin: 0;
  padding-inline: 0.95rem;
  font-size: 0.74rem;
  font-weight: 600;
  letter-spacing: 0.05em;
  text-transform: uppercase;
  color: var(--ios-label-2);
}
.admin-form__heading i {
  font-size: 0.78rem;
  color: var(--ios-blue);
}
/* footnote under a section header */
.admin-form__hint {
  margin: 0 0 0.2rem;
  padding-inline: 0.95rem;
  font-size: 0.78rem;
  line-height: 1.4;
  color: var(--ios-label-2);
}
.ios-card {
  display: flex;
  flex-direction: column;
  gap: 1rem;
  padding: 1rem;
  border-radius: 18px;
  background: var(--ios-card);
  border: 0.5px solid var(--ios-card-edge);
  box-shadow: var(--ios-card-shadow);
}
.ios-card--flush {
  gap: 0;
  padding: 0;
  overflow: hidden;
}
.admin-form__field {
  display: flex;
  flex-direction: column;
  gap: 0.4rem;
  min-width: 0;
}
.admin-form__field > label,
.admin-form__field > .admin-form__limit-label {
  padding-inline: 0.2rem;
  font-size: 0.86rem;
  font-weight: 600;
}
.admin-form__field > small {
  padding-inline: 0.2rem;
  font-size: 0.76rem;
  color: var(--ios-label-2);
}
.admin-form__error,
.admin-form__field > small.admin-form__error {
  color: var(--ios-red);
}
/* filled fields, no borders; a soft blue ring when focused */
.admin-form :deep(.p-inputtext),
.admin-form :deep(.p-textarea),
.admin-form :deep(.p-treeselect),
.admin-form :deep(.nstep) {
  border-color: var(--ios-field-edge);
  border-radius: 12px;
  background: var(--ios-fill);
  box-shadow: none;
  transition:
    background-color 0.2s ease,
    box-shadow 0.2s ease;
}
.admin-form :deep(.p-inputtext:enabled:focus),
.admin-form :deep(.p-textarea:enabled:focus),
.admin-form :deep(.p-treeselect.p-focus),
.admin-form :deep(.nstep:focus-within) {
  border-color: transparent;
  background: var(--ios-card);
  box-shadow: 0 0 0 2px color-mix(in srgb, var(--ios-blue) 55%, transparent), 0 0 0 6px color-mix(in srgb, var(--ios-blue) 14%, transparent);
}
.admin-form :deep(.p-inputtext.p-invalid),
.admin-form :deep(.nstep--invalid) {
  box-shadow: 0 0 0 2px color-mix(in srgb, var(--ios-red) 60%, transparent);
}
.admin-form :deep(.nstep) {
  min-height: 2.9rem;
  border-radius: 14px;
}
.admin-form :deep(.nstep__btn) {
  color: var(--ios-blue);
  border-color: transparent;
  border-inline-color: transparent;
  background: transparent;
  transition:
    background-color 0.15s ease,
    transform 0.12s ease;
}
.admin-form :deep(.nstep__btn:not(:disabled):hover) {
  background: color-mix(in srgb, var(--ios-blue) 8%, transparent);
}
.admin-form :deep(.nstep__btn:not(:disabled):active) {
  transform: scale(0.92);
}
.admin-form :deep(.nstep__input) {
  font-size: 1.05rem;
  font-weight: 600;
  font-variant-numeric: tabular-nums;
}
.admin-form__limits {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 1rem;
}
/* the traffic, with its unit switch and readout: a row of its own under the two user limits */
.admin-form__field--wide {
  grid-column: 1 / -1;
}
.admin-form__limit-label {
  display: flex;
  align-items: center;
  gap: 0.45rem;
}
.admin-form__limit-label i {
  font-size: 0.8rem;
  color: var(--ios-blue);
}

/* Permissions: a card that folds open into an iOS list */
.admin-caps {
  border-radius: 18px;
  background: var(--ios-card);
  border: 0.5px solid var(--ios-card-edge);
  box-shadow: var(--ios-card-shadow);
  overflow: hidden;
}
.admin-caps__summary {
  display: flex;
  align-items: center;
  gap: 0.8rem;
  width: 100%;
  padding: 0.9rem 1rem;
  border: 0;
  background: transparent;
  color: inherit;
  font: inherit;
  text-align: start;
  cursor: pointer;
  transition: background-color 0.15s ease;
}
.admin-caps__summary:hover:not(:disabled) {
  background: var(--ios-hover);
}
.admin-caps__summary:disabled {
  opacity: 0.6;
  cursor: not-allowed;
}
.admin-caps__badge {
  flex-shrink: 0;
  width: 2.3rem;
  height: 2.3rem;
  border-radius: 11px;
  display: grid;
  place-items: center;
  color: #fff;
  background: linear-gradient(160deg, #a78bfa, #7c3aed 75%);
  box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.22);
}
.admin-caps__summary-body {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 0.35rem;
}
.admin-caps__title {
  font-weight: 600;
  font-size: 0.95rem;
  letter-spacing: -0.01em;
  line-height: 1.2;
}
.admin-caps__empty {
  font-size: 0.8rem;
  color: var(--ios-label-2);
}
.admin-caps__chips {
  display: flex;
  flex-wrap: wrap;
  gap: 0.35rem;
}
.admin-caps__chip {
  display: inline-flex;
  align-items: center;
  gap: 0.3rem;
  max-width: 100%;
  padding: 0.2rem 0.55rem;
  border-radius: 999px;
  font-size: 0.72rem;
  font-weight: 600;
  color: var(--cap, var(--ios-blue));
  background: color-mix(in srgb, var(--cap, var(--ios-blue)) 12%, transparent);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
.admin-caps__chip i {
  font-size: 0.7rem;
}
.admin-caps__meta {
  flex-shrink: 0;
  display: flex;
  align-items: center;
  gap: 0.45rem;
  color: var(--ios-label-2);
}
.admin-caps__count {
  font-size: 0.78rem;
  font-weight: 500;
  white-space: nowrap;
}
.admin-caps__caret,
.admin-form__caret {
  font-size: 0.8rem;
  color: var(--ios-label-3);
  transition: transform 0.32s cubic-bezier(0.32, 0.72, 0, 1);
}
.admin-caps__caret--open,
.admin-form__caret--open {
  transform: rotate(180deg);
}
.admin-caps__panel {
  display: flex;
  flex-direction: column;
  padding: 0 0 0.75rem;
  border-top: 0.5px solid var(--ios-sep);
}
.admin-caps__hint {
  margin: 0.7rem 1rem 0.3rem;
  font-size: 0.78rem;
  line-height: 1.4;
  color: var(--ios-label-2);
}
/* each permission: a list row, a coloured tile (gray when off), a hairline under the text, a green switch */
.admin-caps__row {
  position: relative;
  display: flex;
  align-items: center;
  gap: 0.8rem;
  padding: 0.7rem 1rem;
  cursor: pointer;
  transition: background-color 0.15s ease;
  --p-toggleswitch-checked-background: var(--ios-green);
  --p-toggleswitch-checked-hover-background: var(--ios-green);
}
.admin-caps__row:hover {
  background: var(--ios-hover);
}
.admin-caps__row + .admin-caps__row::before {
  content: '';
  position: absolute;
  top: 0;
  inset-inline-start: calc(1rem + 2rem + 0.8rem);
  inset-inline-end: 0;
  height: 1px;
  background: var(--ios-sep);
  transform: scaleY(0.5);
  transform-origin: top;
}
.admin-caps__row-icon {
  flex-shrink: 0;
  width: 2rem;
  height: 2rem;
  border-radius: 9px;
  display: grid;
  place-items: center;
  font-size: 0.85rem;
  color: #fff;
  background: var(--ios-gray-tile);
  transition: background-color 0.25s ease;
}
.admin-caps__row--on .admin-caps__row-icon {
  background: linear-gradient(160deg, color-mix(in srgb, var(--cap, var(--ios-blue)) 78%, #fff), var(--cap, var(--ios-blue)) 72%);
}
.admin-caps__row-text {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 0.12rem;
}
.admin-caps__row-label {
  font-weight: 600;
  font-size: 0.9rem;
  letter-spacing: -0.01em;
  line-height: 1.25;
}
.admin-caps__row-text small {
  color: var(--ios-label-2);
  font-size: 0.75rem;
  line-height: 1.35;
}
.admin-caps__done {
  align-self: flex-end;
  margin: 0.5rem 1rem 0;
}

/* Advanced: a disclosure row; its fields fold open under it */
.admin-form__toggle {
  display: flex;
  align-items: center;
  gap: 0.75rem;
  width: 100%;
  padding: 0.85rem 1rem;
  border: 0;
  background: transparent;
  color: inherit;
  font: inherit;
  font-size: 0.95rem;
  font-weight: 500;
  text-align: start;
  cursor: pointer;
  transition: background-color 0.15s ease;
}
.admin-form__toggle:hover {
  background: var(--ios-hover);
}
.admin-form__toggle > .pi-sliders-h {
  flex-shrink: 0;
  width: 2rem;
  height: 2rem;
  border-radius: 9px;
  display: grid;
  place-items: center;
  font-size: 0.85rem;
  color: #fff;
  background: linear-gradient(160deg, #a1a1aa, #71717a 75%);
}
.admin-form__toggle-hint {
  max-width: 45%;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  font-size: 0.82rem;
  font-weight: 400;
  color: var(--ios-label-2);
}
.admin-form__advanced {
  display: flex;
  flex-direction: column;
  gap: 1rem;
  padding: 1rem;
  border-top: 0.5px solid var(--ios-sep);
}
.admin-form__count {
  padding: 0 0.45rem;
  border-radius: 999px;
  font-size: 0.7rem;
  color: var(--ios-blue);
  background: color-mix(in srgb, var(--ios-blue) 12%, transparent);
}

/* folding open and shut: softly, on the iOS curve */
.ios-fold-enter-active,
.ios-fold-leave-active {
  transition:
    opacity 0.26s ease,
    transform 0.34s cubic-bezier(0.32, 0.72, 0, 1);
}
.ios-fold-enter-from,
.ios-fold-leave-to {
  opacity: 0;
  transform: translateY(-6px);
}

/* the used traffic: a soft filled row, a tinted Reset capsule */
.admin-used {
  display: grid;
  grid-template-columns: 1fr auto;
  grid-template-rows: auto auto;
  align-items: center;
  column-gap: 0.4rem;
  padding: 0.55rem 0.55rem 0.55rem 0.9rem;
  min-height: 2.9rem;
  border-radius: 14px;
  background: var(--ios-fill-soft);
}
.admin-used__label {
  grid-column: 1;
  font-size: 0.74rem;
  font-weight: 600;
  color: var(--ios-label-2);
}
.admin-used__value {
  grid-column: 1;
  font-size: 1rem;
  font-variant-numeric: tabular-nums;
  white-space: nowrap;
  text-align: start;
}
.admin-used--reset .admin-used__value {
  text-decoration: line-through;
  color: var(--ios-label-2);
}
.admin-used__reset {
  grid-column: 2;
  grid-row: 1 / span 2;
  display: inline-flex;
  align-items: center;
  gap: 0.35rem;
  height: 2rem;
  padding: 0 0.8rem;
  border: 0;
  border-radius: 999px;
  color: var(--ios-orange);
  background: color-mix(in srgb, var(--ios-orange) 14%, transparent);
  font: inherit;
  font-size: 0.8rem;
  font-weight: 600;
  cursor: pointer;
  transition:
    background-color 0.15s ease,
    transform 0.12s ease;
}
.admin-used__reset:not(:disabled):hover {
  background: color-mix(in srgb, var(--ios-orange) 22%, transparent);
}
.admin-used__reset:not(:disabled):active {
  transform: scale(0.95);
}
.admin-used__reset i {
  font-size: 0.75rem;
}
.admin-used--reset .admin-used__reset {
  color: var(--ios-label-2);
  background: var(--ios-card);
}
.admin-used__reset:disabled {
  opacity: 0.4;
  cursor: default;
}
.admin-used__pending {
  display: inline-flex;
  align-items: center;
  gap: 0.35rem;
  padding-inline: 0.2rem;
  font-weight: 600;
  color: var(--ios-orange);
}

/* Reset password: a tinted capsule, not an everyday action */
.admin-form__reset-row {
  display: flex;
}
.admin-form__reset.p-button {
  border: 0;
  border-radius: 999px;
  color: var(--ios-orange);
  background: color-mix(in srgb, var(--ios-orange) 12%, transparent);
}
.admin-form__reset.p-button:not(:disabled):hover {
  color: var(--ios-orange);
  background: color-mix(in srgb, var(--ios-orange) 20%, transparent);
}

/* the buttons: always at the bottom, on a frosted bar the form scrolls under; Save in Apple's blue. No room for the
   home indicator under them: the sheet floats in the middle of the screen, already clear of it (that room was an
   empty band under the buttons in the installed iPhone app, the page hidden behind it) */
.admin-form__actions {
  position: sticky;
  bottom: 0;
  z-index: 2;
  display: flex;
  flex-wrap: wrap;
  justify-content: flex-end;
  align-items: center;
  gap: 0.5rem;
  margin: 0 -1.1rem;
  padding: 0.75rem 1.1rem 0.9rem;
  border-top: 0.5px solid var(--ios-sep);
  background: color-mix(in srgb, var(--ios-bg) 78%, transparent);
  -webkit-backdrop-filter: blur(20px) saturate(1.8);
  backdrop-filter: blur(20px) saturate(1.8);
}
.admin-form__actions :deep(.p-button-text) {
  color: var(--ios-blue);
  font-weight: 500;
}
.admin-form__actions :deep(.p-button:not(.p-button-text)) {
  --p-button-primary-background: var(--ios-blue);
  --p-button-primary-border-color: var(--ios-blue);
  --p-button-primary-hover-background: color-mix(in srgb, var(--ios-blue) 88%, #000);
  --p-button-primary-hover-border-color: color-mix(in srgb, var(--ios-blue) 88%, #000);
  --p-button-primary-active-background: color-mix(in srgb, var(--ios-blue) 78%, #000);
  --p-button-primary-active-border-color: color-mix(in srgb, var(--ios-blue) 78%, #000);
  --p-button-primary-color: #fff;
  --p-button-primary-hover-color: #fff;
  --p-button-primary-active-color: #fff;
  --p-primary-color: var(--ios-blue);
  min-width: 6.5rem;
  border-radius: 999px;
  font-weight: 600;
  box-shadow: 0 6px 16px -8px color-mix(in srgb, var(--ios-blue) 75%, transparent);
}
:global(.admin-form__node--muted .p-tree-node-label) {
  opacity: 0.55;
}
@media (max-width: 640px) {
  .admin-form__limits {
    grid-template-columns: 1fr;
  }
  .admin-form__reset {
    width: 100%;
  }
  .admin-caps__summary {
    align-items: flex-start;
  }
  .admin-caps__meta {
    flex-direction: column;
    align-items: flex-end;
    gap: 0.25rem;
    padding-top: 0.15rem;
  }
  .admin-caps__row {
    align-items: flex-start;
  }
  .admin-caps__row :deep(.p-toggleswitch) {
    margin-top: 0.15rem;
  }
  .admin-caps__done {
    width: calc(100% - 2rem);
  }
}
@media (prefers-reduced-motion: reduce) {
  .ios-fold-enter-active,
  .ios-fold-leave-active {
    transition: none;
  }
}
</style>

<style>
/* The sheet itself (the Dialog is teleported to <body>, so not scoped): the iOS system colours for the form inside,
   the grouped background, a large radius, and the iOS spring as it opens */
.ios-sheet {
  /* light: a very light, slightly cool white (iOS's own #f2f2f7 grey read dark next to the panel's light blue), and
     fields barely filled, their edge kept by a faint hairline (--ios-field-edge) */
  --ios-bg: #f7f8fc;
  --ios-card: #ffffff;
  --ios-fill: #f4f6fa;
  --ios-fill-soft: rgba(120, 130, 160, 0.06);
  --ios-field-edge: rgba(60, 70, 100, 0.1);
  --ios-card-edge: rgba(60, 70, 100, 0.08);
  --ios-card-shadow: 0 1px 2px rgba(30, 40, 80, 0.04), 0 4px 14px -8px rgba(30, 40, 80, 0.12);
  /* a row under the mouse: a faint blue tint on the white card (a grey matched the sheet and the card faded into it) */
  --ios-hover: color-mix(in srgb, #007aff 5%, #ffffff);
  --ios-sep: rgba(60, 60, 67, 0.29);
  --ios-label-2: rgba(60, 60, 67, 0.6);
  --ios-label-3: rgba(60, 60, 67, 0.3);
  --ios-gray-tile: #c7c7cc;
  --ios-blue: #007aff;
  --ios-green: #34c759;
  --ios-orange: #ff9500;
  --ios-red: #ff3b30;
}
.app-dark .ios-sheet {
  --ios-bg: #1c1c1e;
  --ios-card: #2c2c2e;
  --ios-fill: rgba(118, 118, 128, 0.24);
  --ios-fill-soft: rgba(118, 118, 128, 0.14);
  --ios-field-edge: transparent;
  --ios-card-edge: rgba(84, 84, 88, 0.35);
  --ios-card-shadow: none;
  --ios-hover: rgba(118, 118, 128, 0.16);
  --ios-sep: rgba(84, 84, 88, 0.65);
  --ios-label-2: rgba(235, 235, 245, 0.6);
  --ios-label-3: rgba(235, 235, 245, 0.3);
  --ios-gray-tile: #48484a;
  --ios-blue: #0a84ff;
  --ios-green: #30d158;
  --ios-orange: #ff9f0a;
  --ios-red: #ff453a;
}
/* (doubled: above the glass themes' own dialog look) */
html .ios-sheet.ios-sheet.p-dialog {
  /* PrimeVue's 90%, but always clear of the home indicator (and the status bar: the sheet is centred) by 0.75rem at
     least, also on a short screen or a phone turned sideways: the button bar has no room of its own for it */
  max-height: min(90%, calc(100% - 2 * (env(safe-area-inset-bottom, 0px) + 0.75rem)));
  overflow: hidden;
  border: 0.5px solid var(--ios-sep);
  border-radius: 26px;
  background: var(--ios-bg);
  box-shadow:
    0 30px 80px -20px rgba(0, 0, 0, 0.35),
    0 10px 30px -15px rgba(0, 0, 0, 0.2);
}
/* In with the iOS spring, out softly and quickly, together with the dimmed page behind it. PrimeVue animates the
   dialog with these two classes; an animation on the sheet itself also replaced its way out (it played the way in
   again, the sheet stayed while the page behind it brightened). */
html .ios-sheet.ios-sheet.p-dialog-enter-active {
  animation: ios-sheet-in 0.5s cubic-bezier(0.32, 0.72, 0, 1);
}
html .ios-sheet.ios-sheet.p-dialog-leave-active {
  animation: ios-sheet-out 0.18s cubic-bezier(0, 0, 0.2, 1) forwards;
}
/* the dimmed page behind it fades a little longer than the sheet, so it never brightens around a sheet still there */
html .ios-sheet-mask.ios-sheet-mask.p-overlay-mask-leave-active {
  animation-duration: 0.26s;
}
.ios-sheet .ios-sheet__header {
  padding: 1.25rem 1.1rem 0.85rem;
  background: transparent;
}
.ios-sheet .ios-sheet__content {
  padding: 0.35rem 1.1rem 0;
  background: transparent;
}
.ios-sheet .p-dialog-header-actions .p-button {
  width: 1.9rem;
  height: 1.9rem;
  border-radius: 999px;
  color: var(--ios-label-2);
  background: rgba(120, 130, 160, 0.12);
}
.ios-sheet .p-dialog-header-actions .p-button:hover {
  background: rgba(120, 130, 160, 0.2);
}
@keyframes ios-sheet-out {
  to {
    opacity: 0;
    transform: translateY(8px) scale(0.98);
  }
}
@keyframes ios-sheet-in {
  from {
    opacity: 0;
    transform: translateY(18px) scale(0.97);
  }
  to {
    opacity: 1;
    transform: none;
  }
}
@media (prefers-reduced-motion: reduce) {
  html .ios-sheet.ios-sheet.p-dialog-enter-active,
  html .ios-sheet.ios-sheet.p-dialog-leave-active {
    animation-duration: 0.01s;
  }
}
</style>
