<template>
  <MultiSelect
    v-model="selected"
    :options="categoryOptions"
    option-label="label"
    option-value="value"
    filter
    display="chip"
    class="w-full"
    :placeholder="t('proxy.categoriesPlaceholder')"
  >
    <!-- each category in its own colour, as the Proxies list showed it (categoryColor / categoryTagStyle) -->
    <template #chip="{ value, removeCallback }">
      <span class="pcm-chip" :style="categoryTagStyle(value)">
        <span class="pcm-chip__label">{{ categoryName(value) }}</span>
        <button type="button" class="pcm-chip__remove" :aria-label="`${t('common.delete')}: ${categoryName(value)}`" @click.stop="removeCallback($event, value)">
          <i class="pi pi-times-circle" aria-hidden="true" />
        </button>
      </span>
    </template>
    <template #option="{ option }">
      <span class="pcm-option">
        <span class="pcm-option__dot" :style="{ background: categoryColor(option.value) }" aria-hidden="true" />
        <span>{{ option.label }}</span>
      </span>
    </template>
    <template #dropdownicon>
      <i class="pi pi-list" />
    </template>
    <template #filtericon>
      <i class="pi pi-search" />
    </template>
    <template #header>
      <div class="font-medium px-3 py-2">{{ t('proxy.categoriesHeader') }}</div>
    </template>
    <template #footer>
      <div class="p-3 flex flex-col gap-2 border-t border-surface-200 dark:border-surface-700">
        <div class="flex flex-row gap-2 items-center">
          <InputText
            v-model="draftCategory"
            class="flex-1 min-w-0"
            :placeholder="t('proxy.categoriesAddPlaceholder')"
            @keyup.enter="addDraftCategory"
          />
          <Button
            type="button"
            :label="t('proxy.categoriesAddNew')"
            severity="secondary"
            variant="text"
            size="small"
            icon="pi pi-plus"
            :disabled="!draftCategory.trim()"
            class="shrink-0"
            @click="addDraftCategory"
          />
        </div>
        
      </div>
    </template>
  </MultiSelect>
</template>

<script setup lang="ts">
import { computed, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import MultiSelect from 'primevue/multiselect'
import InputText from 'primevue/inputtext'
import Button from 'primevue/button'
import { categoryName } from '@/shared/utils/protocols'
import { categoryColor, categoryTagStyle } from '@/shared/utils/proto-color'

const props = defineProps<{
  modelValue: string[]
  suggestedCategories?: string[]
}>()

const emit = defineEmits<{
  'update:modelValue': [value: string[]]
}>()

const { t } = useI18n()
const draftCategory = ref('')

const selected = computed({
  get: () => normalizeCategories(props.modelValue),
  set: (value) => emit('update:modelValue', normalizeCategories(value)),
})

const categoryOptions = computed(() => {
  const set = new Set<string>()
  for (const raw of props.suggestedCategories ?? []) {
    const category = raw?.trim()
    if (category) set.add(category)
  }
  for (const category of selected.value) {
    set.add(category)
  }
  // Shown by name (stored as they are): "down:tls_h1" → "Down:TLS_H1"
  return [...set].sort((a, b) => a.localeCompare(b)).map((value) => ({ value, label: categoryName(value) }))
})

function normalizeCategories(categories: string[] | null | undefined): string[] {
  const out: string[] = []
  const seen = new Set<string>()
  for (const raw of categories ?? []) {
    const category = String(raw ?? '').trim()
    if (!category || seen.has(category)) continue
    seen.add(category)
    out.push(category)
  }
  return out
}

function addDraftCategory() {
  const category = draftCategory.value.trim()
  if (!category) return
  if (!selected.value.includes(category)) {
    selected.value = [...selected.value, category]
  }
  draftCategory.value = ''
}

function clearAll() {
  selected.value = []
}
</script>

<style scoped>
.pcm-chip {
  display: inline-flex;
  align-items: center;
  gap: 0.3rem;
  height: 1.6rem;
  padding-inline: 0.6rem 0.3rem;
  border-radius: 999px;
  font-size: 0.82rem;
  font-weight: 600;
  white-space: nowrap;
}
.pcm-chip__remove {
  display: grid;
  place-items: center;
  width: 1.15rem;
  height: 1.15rem;
  padding: 0;
  border: 0;
  border-radius: 50%;
  color: inherit;
  background: transparent;
  opacity: 0.75;
  cursor: pointer;
}
.pcm-chip__remove:hover {
  opacity: 1;
}
.pcm-chip__remove i {
  font-size: 0.85rem;
}
.pcm-option {
  display: inline-flex;
  align-items: center;
  gap: 0.55rem;
}
.pcm-option__dot {
  flex: none;
  width: 0.65rem;
  height: 0.65rem;
  border-radius: 50%;
}
</style>
