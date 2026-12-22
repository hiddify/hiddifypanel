<template>
  <div class="account-page">
    <PageHeader :title="t('account.title')" :subtitle="t('account.subtitle')" />

    <div v-if="loading" class="account-skeleton">
      <Skeleton height="7rem" border-radius="20px" />
      <Skeleton height="16rem" border-radius="20px" />
    </div>

    <Message v-else-if="loadError" severity="error" :closable="false">{{ loadError }}</Message>

    <template v-else-if="me">
      <!-- Four blocks: limits | security, default outbound | configs -->
      <div class="account-grid">
        <!-- Limits and usage -->
        <section class="account-card">
          <!-- Who I am -->
          <div class="account-hero account-hero--inline">
            <span class="account-hero__avatar" :class="{ 'account-hero__avatar--super': isSuper }">
              <i class="pi" :class="isSuper ? 'pi-crown' : 'pi-user'" />
            </span>
            <div class="account-hero__body">
              <div class="account-hero__name">{{ me.name }}</div>
              <div class="account-hero__meta">
                <span class="account-mode" :class="`account-mode--${me.mode}`">{{ t(`admins.mode.${me.mode}`) }}</span>
                <span v-if="me.parent_name" class="account-hero__chip"><i class="pi pi-sitemap" />{{ t('account.under', { name: me.parent_name }) }}</span>
                <span v-if="me.can_add_admin" class="account-hero__chip"><i class="pi pi-user-plus" />{{ t('account.canAddAdmins') }}</span>
                <span v-if="me.alias" class="account-hero__chip" dir="ltr"><i class="pi pi-at" />{{ me.alias }}</span>
              </div>
            </div>
            <Button
              :icon="copied ? 'pi pi-check' : 'pi pi-copy'"
              :label="copied ? t('common.copied') : t('account.copyLink')"
              severity="secondary"
              outlined
              size="small"
              class="account-hero__copy"
              @click="copyLink"
            />
          </div>
          <!-- Install the panel as an app (only when this browser can) -->
          <div v-if="pwa.available.value" class="account-pwa" role="region" :aria-label="t('pwa.bannerTitle')">
            <span class="account-pwa__icon" aria-hidden="true"><i class="pi pi-mobile" /></span>
            <div class="account-pwa__body">
              <div class="account-pwa__title">{{ t('pwa.bannerTitle') }}</div>
              <p class="account-pwa__text">{{ t('pwa.bannerText') }}</p>
            </div>
            <Button icon="pi pi-download" :label="t('pwa.install')" class="account-pwa__btn" :loading="pwaBusy" @click="installPwa" />
          </div>
          <header class="account-card__head">
            <span class="account-card__icon"><i class="pi pi-gauge" /></span>
            <div class="flex-1 min-w-0">
              <h3 class="account-card__title">{{ t('account.limitsTitle') }}</h3>
              <p class="account-card__sub">{{ isSuper ? t('account.superText') : t('account.limitsSub') }}</p>
            </div>
            <span class="account-chip" v-tooltip.top="t('account.subAdmins')"><i class="pi pi-sitemap" />{{ formatCount(me.sub_admins) }}</span>
          </header>
          <UsageMeters :stats="me.stats" :limits="me.limits" :days-to-reset="me.days_to_reset" :sub-admins="me.sub_admins" />
          <Message v-if="nearLimit" severity="warn" :closable="false" size="small">{{ t('account.nearLimit') }}</Message>
        </section>

        <!-- Security -->
        <section class="account-card">
          <header class="account-card__head">
            <span class="account-card__icon account-card__icon--key"><i class="pi pi-cog" /></span>
            <div class="flex-1 min-w-0">
              <h3 class="account-card__title">{{ t('account.settingsTitle') }}</h3>
              <p class="account-card__sub">{{ t('account.settingsSub') }}</p>
            </div>
          </header>
          <div class="account-rows">
            <!-- My interface language -->
            <div class="account-row">
              <span class="account-row__icon account-row__icon--sky"><i class="pi pi-globe" /></span>
              <div class="account-row__text">
                <b>{{ t('account.languageTitle') }}</b>
                <small>{{ t('account.languageHint') }}</small>
              </div>
              <Select
                :model-value="me.lang || PANEL_DEFAULT_LANG"
                :options="languageOptions"
                option-label="label"
                option-value="value"
                :loading="savingLang"
                :disabled="savingLang"
                class="account-lang"
                :aria-label="t('account.languageTitle')"
                @update:model-value="saveLanguage"
              >
                <template #value="{ value }">
                  <span class="account-lang__opt"><span class="account-lang__flag"><FlagIcon v-if="flagOf(value)" :code="flagOf(value)" /><i v-else class="pi pi-globe" /></span>{{ labelOf(value) }}</span>
                </template>
                <template #option="{ option }">
                  <span class="account-lang__opt"><span class="account-lang__flag"><FlagIcon v-if="option.flag" :code="option.flag" /><i v-else class="pi pi-globe" /></span>{{ option.label }}</span>
                </template>
                <template #dropdownicon><i class="pi pi-language" /></template>
              </Select>
            </div>
            <!-- The color of the app icon (the admin panel installed as an app) -->
            <div v-if="appIcon.enabled.value" class="account-row">
              <img :src="appIcon.iconUrl('tile-256')" alt="" class="account-row__app" />
              <div class="account-row__text">
                <b>{{ t('pwa.colorTitle') }}</b>
                <small>{{ t('pwa.colorHint') }}</small>
              </div>
              <PwaColorButton />
            </div>
            <div class="account-row">
              <span class="account-row__icon"><i class="pi pi-key" /></span>
              <div class="account-row__text">
                <b>{{ t('account.passwordTitle') }}</b>
                <small>{{ me.has_password ? t('account.passwordSet') : t('account.passwordNone') }}</small>
              </div>
              <Button :label="me.has_password ? t('account.changePassword') : t('account.setPassword')" icon="pi pi-pencil" size="small" outlined @click="openPassword" />
            </div>
            <div class="account-row account-row--col">
              <PasskeysRow />
            </div>
            <div class="account-row account-row--col">
              <div class="account-row__line">
                <span class="account-row__icon account-row__icon--sky"><i class="pi pi-at" /></span>
                <div class="account-row__text">
                  <b>{{ t('account.aliasTitle') }}</b>
                  <small>{{ me.can_alias ? (me.strong_password ? t('account.aliasHint') : t('account.aliasNeedsStrong')) : t('account.aliasSuper') }}</small>
                </div>
                <span v-if="me.alias" class="account-alias__badge">{{ t('account.aliasOn') }}</span>
              </div>
              <form v-if="me.can_alias" class="account-alias__row" @submit.prevent="saveAlias">
                <InputText
                  v-model="aliasInput"
                  dir="ltr"
                  class="flex-1 min-w-0"
                  autocomplete="off"
                  autocapitalize="none"
                  spellcheck="false"
                  :placeholder="t('account.aliasPlaceholder')"
                  :invalid="!!aliasError"
                  :disabled="!me.strong_password || savingAlias"
                  :aria-label="t('account.aliasTitle')"
                />
                <Button type="submit" icon="pi pi-check" :label="t('common.save')" :loading="savingAlias" :disabled="!me.strong_password || !aliasDirty || !!aliasError" />
              </form>
              <small v-if="aliasError" class="account-form__error">{{ aliasError }}</small>
            </div>
          </div>
        </section>

        <!-- Default outbound -->
        <section v-if="me.outbounds.length || me.capabilities?.override_preferred_outbound" class="account-card">
          <header class="account-card__head">
            <span class="account-card__icon account-card__icon--configs"><i class="pi pi-directions" /></span>
            <div class="flex-1 min-w-0">
              <h3 class="account-card__title">{{ t('account.outboundTitle') }}</h3>
              <p class="account-card__sub">{{ me.capabilities?.override_preferred_outbound ? t('account.outboundSub') : t('account.outboundReadOnly') }}</p>
            </div>
          </header>
          <template v-if="me.outbounds.length">
            <DefaultOutboundSelect v-model="myOutbound" :outbounds="me.outbounds" :inherited="me.inherited_outbound" :disabled="savingOutbound || !me.capabilities?.override_preferred_outbound" input-id="my-outbound" />
            <div v-if="me.capabilities?.override_preferred_outbound" class="account-card__foot">
              <small v-if="outboundDirty" class="text-muted-color">{{ t('account.configsUnsaved') }}</small>
              <Button icon="pi pi-check" :label="t('common.save')" :loading="savingOutbound" :disabled="!outboundDirty" @click="saveOutbound" />
            </div>
          </template>
          <p v-else class="account-empty"><i class="pi pi-inbox" />{{ t('account.outboundNone') }}</p>
        </section>

        <!-- Configs for my users -->
        <section v-if="me.capabilities?.add_extra_sublinks" class="account-card">
          <header class="account-card__head">
            <span class="account-card__icon account-card__icon--configs"><i class="pi pi-paperclip" /></span>
            <div class="flex-1 min-w-0">
              <h3 class="account-card__title">{{ t('account.configsTitle') }}</h3>
              <p class="account-card__sub">{{ t('account.configsSub') }}</p>
            </div>
            <span v-if="configs.length" class="account-chip">{{ configs.length }}</span>
          </header>
          <p v-if="!configs.length" class="account-empty"><i class="pi pi-inbox" />{{ t('account.configsEmpty') }}</p>
          <p v-else class="account-empty account-empty--solid"><i class="pi pi-paperclip" />{{ t('account.configsCount', { n: configs.length }, configs.length) }}</p>
          <div class="account-card__foot">
            <small v-if="me.inherited_configs" class="text-muted-color">{{ t('account.inheritedConfigs', { n: me.inherited_configs }) }}</small>
            <Button icon="pi pi-pencil" :label="t('account.editConfigs')" outlined @click="configsDialog = true" />
          </div>
        </section>
      </div>

      <!-- My users' page: brand, support, language, custom page -->
      <section v-if="me.capabilities?.modify_user_extra" class="account-card account-userpage">
        <header class="account-card__head">
          <span class="account-card__icon account-card__icon--configs"><i class="pi pi-palette" /></span>
          <div class="flex-1 min-w-0">
            <h3 class="account-card__title">{{ t('account.userPage.title') }}</h3>
            <p class="account-card__sub">{{ t('account.userPage.sub') }}</p>
          </div>
          <span v-if="overrideCount" class="account-chip">{{ overrideCount }}</span>
        </header>
        <p v-if="!overrideCount" class="account-empty"><i class="pi pi-inbox" />{{ t('account.userPage.none') }}</p>
        <p v-else class="account-empty account-empty--solid"><i class="pi pi-palette" />{{ t('account.userPage.count', { n: overrideCount }, overrideCount) }}</p>
        <div class="account-card__foot">
          <Button icon="pi pi-pencil" :label="t('account.userPage.edit')" outlined @click="userPageDialog = true" />
        </div>
      </section>
      <UserPageForm v-if="me.capabilities?.modify_user_extra" v-model:visible="userPageDialog" :info="me" :languages="me.languages" @saved="onOverridesSaved" />

      <!-- Telegram bot (when the panel has one) -->
      <TelegramConnect v-if="telegramInfo" :connected="me.telegram_connected" class="account-telegram" @check="reloadMe" />

      <!-- Change password -->
      <Dialog v-model:visible="passwordDialog" modal :draggable="false" :header="me.has_password ? t('account.changePassword') : t('account.setPassword')" :style="{ width: 'min(30rem, calc(100vw - 1.5rem))' }">
        <form class="account-form" @submit.prevent="savePassword">
          <!-- Lets password managers pair the new password with this account -->
          <input type="text" name="username" autocomplete="username" :value="me.alias || me.uuid" hidden readonly />
          <div v-if="me.has_password" class="account-form__field">
            <label for="current-password" class="font-medium">{{ t('account.current') }}</label>
            <Password v-model="current" input-id="current-password" :feedback="false" toggle-mask fluid :invalid="wrongCurrent" :input-props="{ autocomplete: 'current-password' }" />
            <small v-if="wrongCurrent" class="account-form__error">{{ t('account.wrongCurrent') }}</small>
          </div>
          <div class="account-form__field">
            <div class="flex items-center justify-between gap-2">
              <label for="new-password" class="font-medium">{{ t('account.new') }}</label>
              <Button type="button" size="small" text icon="pi pi-sparkles" :label="t('account.generate')" @click="generate" />
            </div>
            <Password v-model="next" input-id="new-password" toggle-mask fluid :invalid="weak" :feedback="false" :input-props="{ autocomplete: 'new-password' }" />
            <PasswordRules :password="next" :avoid="avoid" />
          </div>
          <div class="account-form__field">
            <label for="repeat-password" class="font-medium">{{ t('account.repeat') }}</label>
            <Password v-model="repeat" input-id="repeat-password" :feedback="false" toggle-mask fluid :invalid="mismatch" :input-props="{ autocomplete: 'new-password' }" />
            <small v-if="mismatch" class="account-form__error">{{ t('account.mismatch') }}</small>
          </div>
          <Message severity="secondary" :closable="false" size="small" icon="pi pi-info-circle">{{ t('account.loginHint') }}</Message>
        </form>
        <!-- In the content, stuck to the bottom (as in the user form), not the dialog's footer -->
        <div class="dialog-actions flex flex-wrap items-center justify-end gap-2">
          <Button :label="t('common.cancel')" severity="secondary" text @click="passwordDialog = false" />
          <Button icon="pi pi-check" :label="t('account.save')" :loading="saving" :disabled="!canSave" @click="savePassword" />
        </div>
      </Dialog>

      <!-- Configs for all my users -->
      <Dialog v-model:visible="configsDialog" modal :draggable="false" :header="t('account.configsTitle')" :style="{ width: 'min(46rem, calc(100vw - 1.5rem))' }" :breakpoints="{ '640px': '100vw' }">
        <p class="account-card__sub mb-3">{{ t('account.configsSub') }}</p>
        <AdditionalConfigsEditor v-model="configs" :disabled="savingConfigs" :show-errors="configsTouched" :inherited="me.inherited_configs" />
        <!-- In the content, stuck to the bottom (as in the user form), not the dialog's footer -->
        <div class="dialog-actions flex flex-wrap items-center justify-end gap-2">
          <small v-if="configsDirty" class="text-muted-color mr-auto">{{ t('account.configsUnsaved') }}</small>
          <Button :label="t('common.cancel')" severity="secondary" text @click="closeConfigs" />
          <Button icon="pi pi-check" :label="t('account.configsSave')" :loading="savingConfigs" :disabled="!configsDirty" @click="saveConfigs" />
        </div>
      </Dialog>
    </template>
    <PwaInstallDialog v-model:visible="pwaVisible" manual />
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { useToast } from 'primevue/usetoast'
import Button from 'primevue/button'
import Dialog from 'primevue/dialog'
import PwaColorButton from '@/shared/components/PwaColorButton.vue'
import PwaInstallDialog from '@/shared/components/PwaInstallDialog.vue'
import { useAppIcon } from '@/shared/composables/useAppIcon'
import { usePwaInstall } from '@/shared/composables/usePwaInstall'
import Message from 'primevue/message'
import Password from 'primevue/password'
import Select from 'primevue/select'
import Skeleton from 'primevue/skeleton'
import { LANGUAGE_LOOK } from '@/shared/utils/languages'
import PageHeader from '@/shared/components/PageHeader.vue'
import { apiErrorMessage } from '@/core/api/client'
import { formatCount } from '@/shared/utils/format-metrics'
import UsageMeters from '@/features/admins/components/UsageMeters.vue'
import AdditionalConfigsEditor from '@/shared/components/AdditionalConfigsEditor.vue'
import PasswordRules from '@/shared/components/PasswordRules.vue'
import PasskeysRow from '@/features/admins/components/PasskeysRow.vue'
import DefaultOutboundSelect from '@/features/admins/components/DefaultOutboundSelect.vue'
import TelegramConnect from '@/shared/components/TelegramConnect.vue'
import { telegramInfo } from '@/core/panelShell'
import InputText from 'primevue/inputtext'
import { ALIAS_MIN, aliasProblem, generatePassword, isStrongPassword } from '@/shared/utils/password-strength'
import { cleanConfigRows, configRowProblem, type AdditionalConfig } from '@/shared/utils/additional-configs'
import { adminsApi, meterTone, type MyAccount, type OverrideInfo } from '@/features/admins/api'
import UserPageForm from '@/features/admins/components/UserPageForm.vue'
import FlagIcon from '@/shared/components/FlagIcon.vue'


const { t } = useI18n()
const pwa = usePwaInstall()
/** The admin app icon in the color chosen with "PWA Color" (a row of Settings) */
const appIcon = useAppIcon()
const pwaVisible = ref(false)
const pwaBusy = ref(false)
/** The browser's own install dialog when it allows one (Chrome, Edge, Android); else our dialog with the steps. */
async function installPwa() {
  if (!pwa.canPrompt.value) {
    pwaVisible.value = true
    return
  }
  pwaBusy.value = true
  try {
    await pwa.install()
  } catch {
    pwaVisible.value = true // the browser refused: show the steps
  } finally {
    pwaBusy.value = false
  }
}
const toast = useToast()

const me = ref<MyAccount | null>(null)
const passwordDialog = ref(false)
const configsDialog = ref(false)
const loading = ref(true)
const loadError = ref<string | null>(null)
const copied = ref(false)

const current = ref('')
const next = ref('')
const repeat = ref('')
const wrongCurrent = ref(false)
const saving = ref(false)

const configs = ref<AdditionalConfig[]>([])
const savedConfigs = ref('[]')
const configsTouched = ref(false)
const savingConfigs = ref(false)
const configsDirty = computed(() => JSON.stringify(cleanConfigRows(configs.value)) !== savedConfigs.value)

function setConfigs(rows: AdditionalConfig[]) {
  configs.value = rows.map((row) => [...row] as AdditionalConfig)
  savedConfigs.value = JSON.stringify(cleanConfigRows(configs.value))
}

const myOutbound = ref<number | null>(null)
const savedOutbound = ref<number | null>(null)
const savingOutbound = ref(false)
const outboundDirty = computed(() => myOutbound.value !== savedOutbound.value)

async function saveOutbound() {
  savingOutbound.value = true
  try {
    await adminsApi.setMyOutbound(myOutbound.value)
    savedOutbound.value = myOutbound.value
    toast.add({ severity: 'success', summary: t('account.outboundSaved'), life: 3000 })
  } catch (err) {
    toast.add({ severity: 'error', summary: t('common.saveFailed'), detail: apiErrorMessage(err), life: 6000 })
  } finally {
    savingOutbound.value = false
  }
}

async function saveConfigs() {
  configsTouched.value = true
  if (configs.value.some((c) => configRowProblem(c)) || savingConfigs.value) return
  savingConfigs.value = true
  try {
    setConfigs(await adminsApi.saveMyConfigs(cleanConfigRows(configs.value)))
    configsTouched.value = false
    configsDialog.value = false
    toast.add({ severity: 'success', summary: t('account.configsSaved'), life: 3000 })
  } catch (err) {
    toast.add({ severity: 'error', summary: t('common.saveFailed'), detail: apiErrorMessage(err), life: 6000 })
  } finally {
    savingConfigs.value = false
  }
}

const isSuper = computed(() => me.value?.mode === 'super_admin')

const userPageDialog = ref(false)
const overrideCount = computed(() => Object.keys(me.value?.override_settings ?? {}).length)
function onOverridesSaved(info: OverrideInfo) {
  if (me.value) me.value = { ...me.value, ...info }
}
const nearLimit = computed(() => {
  const m = me.value
  if (!m?.limits) return false
  return [
    meterTone(m.stats.online, m.limits.max_online_users),
    meterTone(m.stats.quota_used?.max_active_users ?? m.stats.active, m.limits.max_active_users),
    meterTone(m.stats.quota_used?.max_users ?? m.stats.total, m.limits.max_users),
    meterTone(m.stats.quota_used?.max_total_usage_GB ?? m.stats.usage_GB, m.limits.max_total_usage_GB),
  ].some((tone) => tone === 'danger')
})
/** A new password may not contain these (same rule as the server). */
const avoid = computed(() => [me.value?.name, me.value?.alias, me.value?.uuid])
const weak = computed(() => next.value.length > 0 && !isStrongPassword(next.value, avoid.value))
const mismatch = computed(() => repeat.value.length > 0 && repeat.value !== next.value)
const canSave = computed(
  () => isStrongPassword(next.value, avoid.value) && repeat.value === next.value && (!me.value?.has_password || current.value.length > 0) && !saving.value,
)

// ---- Alias (sign-in username)
const aliasInput = ref('')
const savingAlias = ref(false)
const aliasServerError = ref<string | null>(null)
const aliasDirty = computed(() => aliasInput.value.trim().toLowerCase() !== (me.value?.alias ?? ''))
const aliasError = computed(() => {
  const problem = aliasProblem(aliasInput.value)
  if (problem) return t(`account.aliasProblem.${problem}`, { n: ALIAS_MIN })
  return aliasServerError.value
})
watch(aliasInput, () => (aliasServerError.value = null))

const savingLang = ref(false)
// The Select treats an empty value as "nothing chosen" (no label, no tick), so the panel's default
// ("" in the API) gets a value of its own here
const PANEL_DEFAULT_LANG = '_default'
const languageOptions = computed(() => [
  // flag '' = no flag of its own (the panel's default, an unknown language): a globe icon
  { value: PANEL_DEFAULT_LANG, flag: '', label: t('account.languageDefault', { name: LANGUAGE_LOOK[me.value?.default_lang ?? 'en']?.name ?? me.value?.default_lang }) },
  ...(me.value?.languages ?? []).map((value) => ({ value, flag: LANGUAGE_LOOK[value]?.flag ?? '', label: LANGUAGE_LOOK[value]?.name ?? value })),
])
const flagOf = (value: string) => languageOptions.value.find((o) => o.value === value)?.flag ?? ''
const labelOf = (value: string) => languageOptions.value.find((o) => o.value === value)?.label ?? value
async function saveLanguage(choice: string) {
  const lang = choice === PANEL_DEFAULT_LANG ? '' : choice
  if (!me.value || savingLang.value || lang === me.value.lang) return
  savingLang.value = true
  try {
    await adminsApi.setMyLanguage(lang)
    me.value.lang = lang
    // The interface language is chosen when the page loads
    window.setTimeout(() => window.location.reload(), 400)
  } catch (err) {
    toast.add({ severity: 'error', summary: t('common.saveFailed'), detail: apiErrorMessage(err), life: 6000 })
    savingLang.value = false
  }
}

async function saveAlias() {
  if (!me.value || aliasError.value || savingAlias.value) return
  savingAlias.value = true
  try {
    const res = await adminsApi.setMyAlias(aliasInput.value.trim().toLowerCase())
    me.value.alias = res.alias
    me.value.login_link = res.login_link
    aliasInput.value = res.alias
    toast.add({ severity: 'success', summary: res.alias ? t('account.aliasSaved', { alias: res.alias }) : t('account.aliasCleared'), life: 4000 })
  } catch (err) {
    aliasServerError.value = apiErrorMessage(err)
  } finally {
    savingAlias.value = false
  }
}

function generate() {
  const password = generatePassword()
  next.value = password
  repeat.value = password
  void navigator.clipboard?.writeText(password).then(() => toast.add({ severity: 'info', summary: t('account.generatedCopied'), life: 3000 }))
}

async function copyLink() {
  if (!me.value) return
  await navigator.clipboard.writeText(me.value.admin_link)
  copied.value = true
  window.setTimeout(() => (copied.value = false), 2000)
}

async function load() {
  loading.value = true
  loadError.value = null
  try {
    me.value = await adminsApi.me()
    setConfigs(me.value.additional_configs ?? [])
    myOutbound.value = savedOutbound.value = me.value.default_outbound ?? null
    aliasInput.value = me.value.alias ?? ''
  } catch (err) {
    loadError.value = apiErrorMessage(err) || t('common.loadFailed')
  } finally {
    loading.value = false
  }
}

/** After talking to the bot: is the Telegram account linked now? (keeps the form as it is) */
async function reloadMe() {
  try {
    const fresh = await adminsApi.me()
    if (me.value) me.value = { ...me.value, telegram_connected: fresh.telegram_connected }
    if (telegramInfo.value) telegramInfo.value = { ...telegramInfo.value, connected: fresh.telegram_connected }
    toast.add({ severity: fresh.telegram_connected ? 'success' : 'info', summary: fresh.telegram_connected ? t('telegram.nowConnected') : t('telegram.notYet'), life: 3500 })
  } catch {
    /* keep what is shown */
  }
}

function openPassword() {
  current.value = next.value = repeat.value = ''
  wrongCurrent.value = false
  passwordDialog.value = true
}

function closeConfigs() {
  configsDialog.value = false
  if (configsDirty.value) setConfigs(JSON.parse(savedConfigs.value) as AdditionalConfig[]) // discard unsaved edits
  configsTouched.value = false
}

async function savePassword() {
  if (!canSave.value) return
  saving.value = true
  wrongCurrent.value = false
  try {
    await adminsApi.changeMyPassword(current.value, next.value)
    toast.add({ severity: 'success', summary: t('account.saved'), life: 4000 })
    current.value = next.value = repeat.value = ''
    if (me.value) {
      me.value.has_password = true
      me.value.strong_password = true
    }
    passwordDialog.value = false
  } catch (err) {
    const code = (err as { response?: { data?: { code?: string } } })?.response?.data?.code
    if (code === 'wrong_current') wrongCurrent.value = true
    else toast.add({ severity: 'error', summary: t('common.saveFailed'), detail: apiErrorMessage(err), life: 6000 })
  } finally {
    saving.value = false
  }
}

onMounted(load)
</script>

<style scoped>
.account-lang {
  min-width: 11rem;
}
.account-lang__opt {
  display: inline-flex;
  align-items: center;
  gap: 0.5rem;
}
.account-lang__flag {
  font-size: 1.15rem;
  line-height: 1;
}
.account-hero.account-hero--inline {
  margin-bottom: 0;
  padding: 0 0 0.9rem;
  border: 0;
  border-bottom: 1px dashed var(--p-content-border-color);
  border-radius: 0;
  background: none;
}
.account-hero {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 1rem 1.1rem;
  padding: 1.35rem 1.5rem;
  margin-bottom: 1rem;
  border-radius: 22px;
  border: 1px solid var(--p-content-border-color);
  background:
    radial-gradient(120% 140% at 0% 0%, color-mix(in srgb, var(--p-primary-color) 14%, transparent), transparent 60%),
    var(--p-content-background);
}
.account-hero__avatar {
  width: 4rem;
  height: 4rem;
  flex-shrink: 0;
  border-radius: 20px;
  display: grid;
  place-items: center;
  font-size: 1.4rem;
  color: var(--p-primary-color);
  background: color-mix(in srgb, var(--p-primary-color) 16%, transparent);
}
.account-hero__avatar--super {
  color: var(--p-amber-600, #d97706);
  background: color-mix(in srgb, var(--p-amber-500, #f59e0b) 18%, transparent);
}
.account-hero__name {
  font-size: 1.45rem;
  font-weight: 700;
  overflow: hidden;
  overflow: clip visible; /* cut sideways only, not the tails of Persian letters */
  text-overflow: ellipsis;
  white-space: nowrap;
}
.account-hero__meta {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 0.35rem 1rem;
  margin-top: 0.3rem;
  font-size: 0.85rem;
}
.account-hero__meta i {
  font-size: 0.75rem;
}
.account-mode {
  --mode-color: var(--p-sky-500, #0ea5e9);
  padding: 0.15rem 0.6rem;
  border-radius: 999px;
  font-size: 0.75rem;
  font-weight: 600;
  color: var(--mode-color);
  background: color-mix(in srgb, var(--mode-color) 12%, transparent);
}
.account-mode--super_admin {
  --mode-color: var(--p-amber-600, #d97706);
}
.account-mode--admin {
  --mode-color: var(--p-violet-500, #8b5cf6);
}

/* Four equal blocks (2 x 2); one column on phones. */
.account-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 1rem;
  align-items: stretch;
}
.account-grid > .account-card {
  justify-content: space-between;
}
@media (max-width: 800px) {
  .account-grid {
    grid-template-columns: minmax(0, 1fr);
  }
}
.account-chip {
  display: inline-flex;
  align-items: center;
  gap: 0.35rem;
  padding: 0.2rem 0.65rem;
  border-radius: 999px;
  font-size: 0.8rem;
  font-weight: 700;
  color: var(--p-text-muted-color);
  background: var(--p-content-hover-background, rgba(127, 127, 127, 0.1));
}
.account-rows {
  display: flex;
  flex-direction: column;
  gap: 0.6rem;
}
.account-row {
  display: flex;
  align-items: center;
  gap: 0.75rem;
  padding: 0.7rem 0.8rem;
  border-radius: 13px;
  border: 1px solid var(--p-content-border-color);
}
.account-row--col {
  flex-direction: column;
  align-items: stretch;
}
.account-row__line {
  display: flex;
  align-items: center;
  gap: 0.75rem;
}
.account-row__icon {
  flex-shrink: 0;
  width: 2.1rem;
  height: 2.1rem;
  border-radius: 10px;
  display: grid;
  place-items: center;
  color: var(--p-amber-600, #d97706);
  background: color-mix(in srgb, var(--p-amber-500, #f59e0b) 14%, transparent);
}
/* The app icon itself, in place of a row's icon */
.account-row__app {
  flex-shrink: 0;
  width: 2.1rem;
  height: 2.1rem;
}
.account-row__icon--sky {
  color: var(--p-sky-500, #0ea5e9);
  background: color-mix(in srgb, var(--p-sky-500, #0ea5e9) 14%, transparent);
}
.account-row__text {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
}
.account-row__text b {
  font-size: 0.9rem;
}
.account-row__text small {
  font-size: 0.78rem;
  line-height: 1.35;
  color: var(--p-text-muted-color);
}
.account-empty--solid {
  border-style: solid;
}
.account-skeleton {
  display: flex;
  flex-direction: column;
  gap: 1rem;
}
.account-hero__body {
  flex: 1;
  min-width: 0;
}
.account-hero__chip {
  display: inline-flex;
  align-items: center;
  gap: 0.35rem;
  color: var(--p-text-muted-color);
}
.account-card__foot {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: flex-end;
  gap: 0.75rem;
}
.account-card__icon--sky {
  color: var(--p-sky-500, #0ea5e9);
  background: color-mix(in srgb, var(--p-sky-500, #0ea5e9) 14%, transparent);
}
.account-form__submit {
  align-self: flex-end;
}
.account-empty {
  display: flex;
  align-items: center;
  gap: 0.5rem;
  margin: 0;
  padding: 0.75rem 0.9rem;
  border-radius: 12px;
  border: 1px dashed var(--p-content-border-color);
  font-size: 0.85rem;
  color: var(--p-text-muted-color);
}
.account-telegram {
  margin-top: 1rem;
}
/* Install as an app: a soft primary banner; the button goes under the text on narrow screens */
.account-pwa {
  display: flex;
  align-items: center;
  gap: 0.9rem;
  padding: 0.9rem 1rem;
  border-radius: 14px;
  border: 1px solid color-mix(in srgb, var(--p-primary-color) 30%, transparent);
  background: linear-gradient(135deg, color-mix(in srgb, var(--p-primary-color) 12%, var(--p-content-background)), var(--p-content-background));
}
.account-pwa__icon {
  flex: 0 0 auto;
  display: grid;
  place-items: center;
  width: 2.75rem;
  height: 2.75rem;
  border-radius: 12px;
  background: var(--p-primary-color);
  color: var(--p-primary-contrast-color);
  font-size: 1.3rem;
}
.account-pwa__body {
  flex: 1 1 auto;
  min-width: 0;
}
.account-pwa__title {
  font-weight: 700;
}
.account-pwa__text {
  margin: 0.15rem 0 0;
  font-size: 0.85rem;
  color: var(--p-text-muted-color);
}
.account-pwa__btn {
  flex: 0 0 auto;
}
@media (max-width: 575px) {
  /* icon and text side by side, the button under them, full width */
  .account-pwa {
    display: grid;
    grid-template-columns: auto 1fr;
    align-items: start;
    gap: 0.75rem;
  }
  .account-pwa__btn {
    grid-column: 1 / -1;
    width: 100%;
  }
}
.account-card {
  display: flex;
  flex-direction: column;
  gap: 1.1rem;
  padding: 1.25rem;
  border-radius: 16px;
  background: var(--p-content-background);
  border: 1px solid var(--p-content-border-color);
  animation: account-in 0.4s ease both;
}
.account-userpage {
  margin-top: 1rem;
}
.account-card + .account-card {
  animation-delay: 80ms;
}
.account-card__head {
  display: flex;
  align-items: center;
  gap: 0.8rem;
}
.account-card__icon {
  width: 2.6rem;
  height: 2.6rem;
  flex-shrink: 0;
  border-radius: 12px;
  display: grid;
  place-items: center;
  color: var(--p-primary-color);
  background: color-mix(in srgb, var(--p-primary-color) 14%, transparent);
}
.account-alias {
  display: flex;
  flex-direction: column;
  gap: 0.45rem;
  padding-top: 1rem;
  border-top: 1px solid var(--p-content-border-color);
}
.account-alias__head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 0.5rem;
}
.account-alias__head i {
  color: var(--p-primary-color);
  font-size: 0.85rem;
}
.account-alias__badge {
  padding: 0.05rem 0.55rem;
  border-radius: 999px;
  font-size: 0.72rem;
  font-weight: 600;
  color: var(--p-green-600, #16a34a);
  background: color-mix(in srgb, var(--p-green-500, #22c55e) 12%, transparent);
}
.account-alias__note {
  margin: 0;
  font-size: 0.82rem;
  color: var(--p-text-muted-color);
}
.account-alias__row {
  display: flex;
  gap: 0.5rem;
}
.account-card__icon--configs {
  color: var(--p-violet-500, #8b5cf6);
  background: color-mix(in srgb, var(--p-violet-500, #8b5cf6) 14%, transparent);
}
.account-card__icon--key {
  color: var(--p-amber-600, #d97706);
  background: color-mix(in srgb, var(--p-amber-500, #f59e0b) 14%, transparent);
}
.account-card__title {
  margin: 0;
  font-size: 1.05rem;
  font-weight: 600;
}
.account-card__sub {
  margin: 0.15rem 0 0;
  font-size: 0.85rem;
  color: var(--p-text-muted-color);
}
.account-unlimited {
  display: flex;
  align-items: center;
  gap: 0.75rem;
  padding: 0.75rem 1rem;
  border-radius: 12px;
  font-size: 0.9rem;
  color: var(--p-text-muted-color);
  background: color-mix(in srgb, var(--p-amber-500, #f59e0b) 8%, transparent);
}
.account-unlimited__sign {
  font-size: 2rem;
  line-height: 1;
  color: var(--p-amber-600, #d97706);
}
.account-facts {
  display: grid;
  grid-template-columns: 1fr;
  gap: 0.75rem;
  margin: 0;
  padding-top: 1rem;
  border-top: 1px solid var(--p-content-border-color);
}
.account-facts dt {
  display: flex;
  align-items: center;
  gap: 0.35rem;
  font-size: 0.78rem;
  color: var(--p-text-muted-color);
  margin-bottom: 0.2rem;
}
.account-facts dt i {
  font-size: 0.72rem;
}
.account-facts dd {
  margin: 0;
  font-weight: 600;
}
.account-form {
  display: flex;
  flex-direction: column;
  gap: 1rem;
}
.account-form__field {
  display: flex;
  flex-direction: column;
  gap: 0.4rem;
}
.account-form__error {
  color: var(--p-red-500, #ef4444);
}
@keyframes account-in {
  from {
    opacity: 0;
    transform: translateY(8px);
  }
  to {
    opacity: 1;
    transform: none;
  }
}
@media (max-width: 640px) {
  .account-hero {
    padding: 1rem;
  }
  .account-hero__copy {
    width: 100%;
  }
  .account-card {
    padding: 1rem;
  }
}
@media (prefers-reduced-motion: reduce) {
  .account-card {
    animation: none;
  }
}
</style>
