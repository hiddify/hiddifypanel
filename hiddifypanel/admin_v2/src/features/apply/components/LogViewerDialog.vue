<script setup lang="ts">
/** Read a past log (its end), refresh it, or download all of it. */
import { computed, onBeforeUnmount, onMounted, ref, useId, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import Button from 'primevue/button'
import Dialog from 'primevue/dialog'
import Message from 'primevue/message'
import { useToast } from 'primevue/usetoast'
import { apiErrorMessage } from '@/core/api/client'
import { useDangerConfirm } from '@/shared/composables/useDangerConfirm'
import axios from 'axios'
import OfflineState from '@/shared/components/OfflineState.vue'
import FileReadyDialog from '@/shared/components/FileReadyDialog.vue'
import { useFileSave } from '@/shared/composables/useFileSave'
import { applyApi, formatSize, logLabel, logTitle, type LogFile } from '@/features/apply/api'
import TerminalView from '@/features/apply/components/TerminalView.vue'
import { AnsiParser, type AnsiSpan } from '@/shared/utils/ansi'

const props = defineProps<{ file: LogFile | null }>()
const visible = defineModel<boolean>('visible', { required: true })
const emit = defineEmits<{ cleared: [] }>()
const { t } = useI18n()
const toast = useToast()
const dangerConfirm = useDangerConfirm()
/** The header is a slot: the dialog is labelled by the title in it. */
const titleId = useId()
/** The last read got no answer at all (not an error from the server). */
const noAnswer = ref(false)
/** In the app installed on an iPhone a download goes to the share sheet (a plain one gets stuck in iOS's preview). */
const fileSave = useFileSave()
async function onDownload(e: MouseEvent) {
  const f = props.file
  if (!fileSave.inIosApp || !f) return
  e.preventDefault()
  const result = await fileSave.save(applyApi.downloadUrl(f.name), f.name)
  if (result === 'failed') toast.add({ severity: 'error', summary: t('common.loadFailed'), life: 5000 })
  // No share sheet (an old iOS): the plain download, as before
  else if (result === 'unsupported') window.location.href = applyApi.downloadUrl(f.name)
}
/** The log's readable name for messages ("WARP (Errors)"), not its file name. */
const fileLabel = computed(() => (props.file ? logLabel(props.file.name, (part) => t(`apply.logs.part.${part}`)) : ''))

const spans = ref<AnsiSpan[]>([])
const loading = ref(false)
const error = ref<string | null>(null)
const truncated = ref(false)

async function load() {
  if (!props.file) return
  loading.value = true
  error.value = null
  // `noAnswer` stays while it reads again, so the No Connection state shows its busy look instead of blinking away
  try {
    const chunk = await applyApi.tail(props.file.name)
    noAnswer.value = false
    spans.value = new AnsiParser().parse(chunk.text)
    truncated.value = chunk.size > chunk.offset - chunk.text.length + 1 && chunk.size > 64 * 1024
  } catch (err) {
    // No answer at all (even after the retry): most likely the device's internet, shown as such
    noAnswer.value = axios.isAxiosError(err) && !err.response
    error.value = apiErrorMessage(err) || t('common.loadFailed')
  } finally {
    loading.value = false
  }
}
function clear() {
  const file = props.file
  if (!file) return
  dangerConfirm({
    header: t('apply.log.clear'),
    message: t('apply.log.clearConfirm', { name: fileLabel.value }),
    acceptLabel: t('apply.log.clear'),
    accept: async () => {
      try {
        await applyApi.clear(file.name)
        spans.value = []
        toast.add({ severity: 'success', summary: t('apply.log.cleared'), life: 2500 })
        emit('cleared')
      } catch (err) {
        toast.add({ severity: 'error', summary: t('apply.log.clearFailed'), detail: apiErrorMessage(err), life: 5000 })
      }
    },
  })
}
// Back in front (an installed iPhone app returning from Telegram or the share sheet) with the log still failed: read it
// again by itself, on a fresh connection
function onVisible() {
  if (document.visibilityState === 'visible' && visible.value && error.value && !loading.value) load()
}
onMounted(() => document.addEventListener('visibilitychange', onVisible))
onBeforeUnmount(() => document.removeEventListener('visibilitychange', onVisible))

watch(visible, (open) => {
  if (open) {
    spans.value = []
    noAnswer.value = false
    void load()
  }
})
</script>

<template>
  <Dialog v-model:visible="visible" modal maximizable :draggable="false" :aria-labelledby="titleId" :style="{ width: 'min(60rem, calc(100vw - 1.5rem))' }" :breakpoints="{ '640px': '100vw' }">
    <!-- The log's readable name, with its file name small under it (which file exactly) -->
    <template #header>
      <div v-if="file" class="lv-head">
        <span :id="titleId" class="lv-title">{{ logTitle(file.name).title }}</span>
        <code class="lv-file" dir="ltr">{{ file.name }}</code>
      </div>
    </template>
    <p v-if="file" class="lv-sub">{{ formatSize(file.size) }} · {{ new Date(file.mtime * 1000).toLocaleString() }}<template v-if="truncated"> · {{ t('apply.log.showingEnd') }}</template></p>
    <OfflineState v-if="noAnswer" :loading="loading" @retry="load" />
    <Message v-else-if="error" severity="error" :closable="false">{{ error }}</Message>
    <TerminalView v-if="!noAnswer" :spans="spans" height="min(60vh, 34rem)" :empty="loading ? t('apply.log.loading') : undefined" />
    <template #footer>
      <Button v-if="file" :label="t('apply.log.clear')" icon="pi pi-trash" severity="danger" text @click="clear" />
      <Button :label="t('legacy.refresh')" icon="pi pi-refresh" severity="secondary" text :loading="loading" @click="load" />
      <a v-if="file" :href="applyApi.downloadUrl(file.name)" download class="lv-download" @click="onDownload"><Button :label="t('apply.log.download')" icon="pi pi-download" severity="secondary" outlined :loading="fileSave.busy.value" /></a>
      <Button :label="t('donation.close')" severity="secondary" @click="visible = false" />
    </template>
  </Dialog>
  <FileReadyDialog :file="fileSave.ready.value" :title="fileLabel" :save-label="t('apply.log.download')" :close-label="t('donation.close')" @save="fileSave.shareReady" @close="fileSave.ready.value = null" />
</template>

<style scoped>
.lv-head {
  display: flex;
  flex-direction: column;
  gap: 0.15rem;
  min-width: 0;
}
.lv-title {
  font-size: 1.2rem;
  font-weight: 700;
  letter-spacing: -0.02em;
  line-height: 1.25;
}
.lv-file {
  align-self: flex-start;
  max-width: 100%;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  padding: 0.05rem 0.45rem;
  border-radius: 6px;
  font-size: 0.72rem;
  color: var(--p-text-muted-color);
  background: rgba(120, 120, 128, 0.12);
}
.lv-sub {
  margin: 0 0 0.7rem;
  font-size: 0.82rem;
  color: var(--p-text-muted-color);
}
.lv-download {
  text-decoration: none;
}
</style>
