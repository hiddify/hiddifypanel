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
  const already =
    props.admin && props.admin.parent_uuid === parentRow.value?.uuid
      ? (props.admin.limits?.[key] || props.admin.stats.quota_used?.[key] || 0)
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
    const least = quota ? quotaFloor(field.key as QuotaField) : 0
    const value = limits.value[field.key]
    const tooHigh = mine !== null && (value === null ? field.optional : value > mine + 1e-9)
    const tooLow = value !== null && least > 0 && value + 1e-9 < least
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
    :pt="{ content: { class: 'admin-form__content' } }"
  >
    <template #header>
      <div class="admin-form__title">
        <span class="admin-form__title-icon"><i class="pi" :class="editing ? 'pi-user-edit' : 'pi-user-plus'" /></span>
        <div class="min-w-0">
          <div class="font-semibold text-lg">{{ editing ? t('admins.form.editTitle', { name: admin?.name }) : t('admins.form.createTitle') }}</div>
          <div class="text-muted-color text-sm">{{ editing ? t('admins.form.editSubtitle') : t('admins.form.createSubtitle') }}</div>
        </div>
      </div>
    </template>

    <form class="admin-form" @submit.prevent="submit">
      <!-- Who -->
      <section class="admin-form__section">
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
        </div>
      </section>

      <!-- Limits -->
      <section class="admin-form__section">
        <h4 class="admin-form__heading"><i class="pi pi-gauge" />{{ t('admins.form.limits') }}</h4>
        <Message v-if="targetIsSuper" severity="info" :closable="false" size="small">{{ t('admins.form.superNoLimits') }}</Message>
        <template v-else>
          <p class="admin-form__hint">{{ t('admins.form.limitsHint') }}</p>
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
        </template>
      </section>

      <!-- Advanced: where the admin sits in the tree, and its UUID -->
      <section class="admin-form__section">
        <button type="button" class="admin-form__toggle" :aria-expanded="showAdvanced" @click="showAdvanced = !showAdvanced">
          <i class="pi pi-sliders-h" />
          <span class="flex-1">{{ t('admins.form.advanced') }}</span>
          <span v-if="!showAdvanced && parentName" class="admin-form__toggle-hint">
            {{ t('admins.form.advancedHint', { name: parentName }) }}<template v-if="configs.length"> · {{ t('admins.form.configsCount', { n: configs.length }, configs.length) }}</template>
          </span>
          <i class="pi pi-angle-down admin-form__caret" :class="{ 'admin-form__caret--open': showAdvanced }" />
        </button>
        <div v-if="showAdvanced" class="admin-form__field">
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
        <div v-if="showAdvanced && !editing" class="admin-form__field">
          <label for="admin-uuid" class="font-medium">UUID</label>
          <div class="flex gap-2">
            <InputText id="admin-uuid" v-model="uuid" dir="ltr" class="flex-1 min-w-0 font-mono text-sm" :invalid="uuidError" :disabled="busy" spellcheck="false" />
            <Button type="button" icon="pi pi-refresh" severity="secondary" outlined :aria-label="t('admins.form.newUuid')" v-tooltip.top="t('admins.form.newUuid')" @click="uuid = randomUuid()" />
          </div>
          <small :class="uuidError ? 'admin-form__error' : 'text-muted-color'">{{ uuidError ? t('admins.form.uuidInvalid') : t('admins.form.uuidHint') }}</small>
        </div>
        <!-- Where this admin's users (and its sub-admins' users) leave through, unless they choose -->
        <div v-if="showAdvanced && canSetOutbound && (tree?.outbounds.length ?? 0) > 0" class="admin-form__field">
          <label for="admin-outbound" class="admin-form__limit-label"><i class="pi pi-directions" />{{ t('admins.form.outbound') }}</label>
          <DefaultOutboundSelect v-model="defaultOutbound" :outbounds="tree?.outbounds ?? []" :inherited="admin?.inherited_outbound ?? null" :disabled="busy" input-id="admin-outbound" />
          <small class="text-muted-color">{{ t('admins.form.outboundHint') }}</small>
        </div>
        <!-- Configs every user of this admin (and of its sub-admins) gets -->
        <div v-if="showAdvanced && canSetConfigs" class="admin-form__field">
          <span class="admin-form__limit-label"><i class="pi pi-paperclip" />{{ t('admins.form.configs') }}<span v-if="configs.length" class="admin-form__count">{{ configs.length }}</span></span>
          <small class="text-muted-color">{{ t('admins.form.configsHint') }}</small>
          <AdditionalConfigsEditor v-model="configs" :disabled="busy" :show-errors="touched" />
        </div>
        <div v-if="showAdvanced" class="admin-form__field">
          <label for="admin-tg" class="font-medium">{{ t('users.form.telegram') }} <span class="text-muted-color font-normal">({{ t('users.form.optional') }})</span></label>
          <InputNumber v-model="telegramId" input-id="admin-tg" :use-grouping="false" :min="0" :disabled="busy" fluid />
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
.admin-form__title {
  display: flex;
  align-items: center;
  gap: 0.75rem;
  min-width: 0;
}
.admin-form__title-icon {
  flex-shrink: 0;
  width: 2.6rem;
  height: 2.6rem;
  border-radius: 12px;
  display: grid;
  place-items: center;
  font-size: 1.1rem;
  color: var(--p-primary-color);
  background: color-mix(in srgb, var(--p-primary-color) 14%, transparent);
}
.admin-form {
  display: flex;
  flex-direction: column;
  gap: 1.25rem;
}
.admin-form__section {
  display: flex;
  flex-direction: column;
  gap: 0.9rem;
}
.admin-form__section + .admin-form__section {
  padding-top: 1.25rem;
  border-top: 1px solid var(--p-content-border-color);
}
.admin-form__heading {
  display: flex;
  align-items: center;
  gap: 0.5rem;
  margin: 0;
  font-size: 0.8rem;
  font-weight: 700;
  letter-spacing: 0.04em;
  text-transform: uppercase;
  color: var(--p-text-muted-color);
}
.admin-form__heading i {
  color: var(--p-primary-color);
}
.admin-form__hint {
  margin: -0.4rem 0 0;
  font-size: 0.85rem;
  color: var(--p-text-muted-color);
}
.admin-form__field {
  display: flex;
  flex-direction: column;
  gap: 0.4rem;
  min-width: 0;
}
.admin-form__error {
  color: var(--p-red-500, #ef4444);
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
  gap: 0.4rem;
  font-weight: 500;
  font-size: 0.9rem;
}
.admin-form__limit-label i {
  font-size: 0.8rem;
  color: var(--p-primary-color);
}
.admin-caps {
  border-radius: 16px;
  border: 1px solid var(--p-content-border-color);
  background: color-mix(in srgb, var(--p-primary-color) 4%, var(--p-content-background, #fff));
  overflow: hidden;
}
.admin-caps--open {
  border-color: color-mix(in srgb, var(--p-primary-color) 35%, var(--p-content-border-color));
  box-shadow: 0 0 0 1px color-mix(in srgb, var(--p-primary-color) 12%, transparent);
}
.admin-caps__summary {
  display: flex;
  align-items: center;
  gap: 0.75rem;
  width: 100%;
  padding: 0.85rem 0.95rem;
  border: 0;
  background: transparent;
  color: inherit;
  font: inherit;
  text-align: start;
  cursor: pointer;
}
.admin-caps__summary:disabled {
  opacity: 0.65;
  cursor: not-allowed;
}
.admin-caps__summary:hover:not(:disabled) .admin-caps__badge {
  transform: scale(1.04);
}
.admin-caps__badge {
  flex-shrink: 0;
  width: 2.4rem;
  height: 2.4rem;
  border-radius: 12px;
  display: grid;
  place-items: center;
  color: var(--p-primary-color);
  background: color-mix(in srgb, var(--p-primary-color) 14%, transparent);
  transition: transform 0.2s ease;
}
.admin-caps__summary-body {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 0.35rem;
}
.admin-caps__title {
  font-weight: 650;
  font-size: 0.95rem;
  line-height: 1.2;
}
.admin-caps__empty {
  font-size: 0.82rem;
  color: var(--p-text-muted-color);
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
  color: var(--cap, var(--p-primary-color));
  background: color-mix(in srgb, var(--cap, var(--p-primary-color)) 12%, transparent);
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
  color: var(--p-text-muted-color);
}
.admin-caps__count {
  font-size: 0.75rem;
  font-weight: 600;
  white-space: nowrap;
}
.admin-caps__caret {
  transition: transform 0.25s ease;
}
.admin-caps__caret--open {
  transform: rotate(180deg);
}
.admin-caps__panel {
  display: flex;
  flex-direction: column;
  gap: 0.55rem;
  padding: 0 0.75rem 0.85rem;
  border-top: 1px solid var(--p-content-border-color);
}
.admin-caps__hint {
  margin: 0.65rem 0.15rem 0.15rem;
  font-size: 0.8rem;
  color: var(--p-text-muted-color);
  line-height: 1.4;
}
.admin-caps__row {
  display: flex;
  align-items: center;
  gap: 0.7rem;
  padding: 0.7rem 0.75rem;
  border-radius: 12px;
  border: 1px solid transparent;
  background: var(--p-content-background, #fff);
  cursor: pointer;
  transition: border-color 0.15s ease, background 0.15s ease;
}
.admin-caps__row--on {
  border-color: color-mix(in srgb, var(--cap, var(--p-primary-color)) 28%, transparent);
  background: color-mix(in srgb, var(--cap, var(--p-primary-color)) 6%, var(--p-content-background, #fff));
}
.admin-caps__row-icon {
  flex-shrink: 0;
  width: 2rem;
  height: 2rem;
  border-radius: 10px;
  display: grid;
  place-items: center;
  font-size: 0.85rem;
  color: var(--p-text-muted-color);
  background: var(--p-content-hover-background, rgba(127, 127, 127, 0.08));
}
.admin-caps__row--on .admin-caps__row-icon {
  color: var(--cap, var(--p-primary-color));
  background: color-mix(in srgb, var(--cap, var(--p-primary-color)) 14%, transparent);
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
  line-height: 1.25;
}
.admin-caps__row-text small {
  color: var(--p-text-muted-color);
  font-size: 0.75rem;
  line-height: 1.35;
}
.admin-caps__done {
  align-self: flex-end;
  margin-top: 0.15rem;
}
.admin-form__toggle {
  display: flex;
  align-items: center;
  gap: 0.5rem;
  width: 100%;
  padding: 0.5rem 0.65rem;
  border: 0;
  border-radius: 10px;
  background: var(--p-content-hover-background, rgba(127, 127, 127, 0.07));
  color: var(--p-text-muted-color);
  font: inherit;
  font-size: 0.88rem;
  text-align: start;
  cursor: pointer;
}
.admin-form__count {
  padding: 0 0.45rem;
  border-radius: 999px;
  font-size: 0.7rem;
  color: var(--p-primary-color);
  background: color-mix(in srgb, var(--p-primary-color) 12%, transparent);
}
.admin-form__toggle-hint {
  max-width: 45%;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  font-size: 0.8rem;
}
.admin-form__toggle:hover {
  color: var(--p-primary-color);
}
.admin-form__caret {
  transition: transform 0.25s ease;
}
.admin-form__caret--open {
  transform: rotate(180deg);
}
/* Always at the bottom of the dialog, also with Advanced open (as in the user form): the form scrolls under it */
.admin-form__actions {
  position: sticky;
  bottom: -1px;
  z-index: 1;
  display: flex;
  flex-wrap: wrap;
  justify-content: flex-end;
  gap: 0.5rem;
  padding: 0.75rem 0 0.1rem;
  background: var(--p-dialog-background, var(--p-content-background));
}
.admin-form__reset-row {
  display: flex;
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
  .admin-caps__count {
    font-size: 0.7rem;
  }
  .admin-caps__row {
    align-items: flex-start;
  }
  .admin-caps__row :deep(.p-toggleswitch) {
    margin-top: 0.15rem;
  }
  .admin-caps__done {
    width: 100%;
  }
}
.admin-used {
  display: grid;
  grid-template-columns: 1fr auto;
  grid-template-rows: auto auto;
  align-items: center;
  column-gap: 0.4rem;
  padding: 0.35rem 0.4rem 0.35rem 0.75rem;
  min-height: 2.6rem;
  border-radius: 10px;
  background: var(--p-content-hover-background, rgba(127, 127, 127, 0.07));
}
.admin-used__label {
  grid-column: 1;
  font-size: 0.74rem;
  font-weight: 600;
  color: var(--p-text-muted-color);
}
.admin-used__value {
  grid-column: 1;
  font-size: 0.95rem;
  white-space: nowrap;
  text-align: start;
}
.admin-used--reset .admin-used__value {
  text-decoration: line-through;
  color: var(--p-text-muted-color);
}
.admin-used__reset {
  grid-column: 2;
  grid-row: 1 / span 2;
  display: inline-flex;
  align-items: center;
  gap: 0.35rem;
  height: 1.9rem;
  padding: 0 0.7rem;
  border: 0;
  border-radius: 999px;
  color: var(--p-amber-700, #b45309);
  background: color-mix(in srgb, var(--p-amber-500, #f59e0b) 14%, transparent);
  font: inherit;
  font-size: 0.78rem;
  font-weight: 600;
  cursor: pointer;
}
.admin-used__reset:not(:disabled):hover {
  background: color-mix(in srgb, var(--p-amber-500, #f59e0b) 24%, transparent);
}
.admin-used__reset i {
  font-size: 0.75rem;
}
.admin-used--reset .admin-used__reset {
  color: var(--p-text-muted-color);
  background: var(--p-content-background);
}
.admin-used__reset:disabled {
  opacity: 0.4;
  cursor: default;
}
.admin-used__pending {
  display: inline-flex;
  align-items: center;
  gap: 0.35rem;
  font-weight: 600;
  color: var(--p-amber-700, #b45309);
}
</style>
