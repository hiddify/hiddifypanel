<script setup lang="ts">
import { computed, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import Popover from 'primevue/popover'
import { useToast } from 'primevue/usetoast'
import type { TagKind } from '../api'
import { pendingTags, saveTags, useTags } from '../useTags'
import TagPicker from './TagPicker.vue'

/** `pinned` (users page): shown first, before the tags, and a "Pin" entry heads the menu; leave it out elsewhere. */
/** `@changed` (a prop here, not an emit: the save may end after a filter unmounted these dots, and its result must still
 *  reach the page) puts a tag list on the account. */
const props = defineProps<{ kind: TagKind; uuid: string; ids: number[]; pinned?: boolean; onChanged?: (ids: number[]) => void }>()
const emit = defineEmits<{ pin: [on: boolean] }>()

const { t } = useI18n()
const toast = useToast()
const { byId, label, color } = useTags()
const pop = ref<InstanceType<typeof Popover> | null>(null)

const MAX_SHOWN = 3
const mine = computed(() => props.ids.map((id) => byId.value.get(id)).filter((tag) => !!tag))
const shown = computed(() => mine.value.slice(0, MAX_SHOWN))
const names = computed(() => mine.value.map((tag) => label(tag!)).join(', '))

/** One tag on or off: from the list wanted now (a save may be on the way), saved in order (useTags saveTags). */
function toggle(id: number, on: boolean) {
  const now = pendingTags(props.uuid) ?? props.ids
  const next = on ? (now.includes(id) ? now : [...now, id]) : now.filter((x) => x !== id)
  const show = props.onChanged ?? (() => undefined)
  saveTags(props.kind, props.uuid, now, next, show, () => toast.add({ severity: 'error', summary: t('tags.saveFailed'), life: 4000 }))
}
/** A tag just created for this account is put on it right away. */
function created(id: number) {
  if (!props.ids.includes(id)) toggle(id, true)
}
</script>

<template>
  <span class="dots">
    <button
      type="button"
      class="dots__btn"
      :class="{ 'dots__btn--empty': !shown.length && !pinned }"
      :aria-label="(pinned ? `${t('tags.pin')} · ` : '') + (shown.length ? `${t('tags.editTags')}: ${names}` : t('tags.addTag'))"
      aria-haspopup="dialog"
      :title="(pinned ? `${t('tags.pin')}${shown.length ? ' · ' : ''}` : '') + (shown.length ? names : pinned ? '' : t('tags.addTag'))"
      @click.stop="pop?.toggle($event)"
    >
      <i v-if="pinned" class="pi pi-thumbtack dots__pin" />
      <span v-if="!shown.length && !pinned" class="dots__ring" />
      <span v-for="(tag, i) in shown" :key="tag!.id" class="dots__dot" :style="{ '--c': color(tag!), zIndex: MAX_SHOWN - i }" />
      <span v-if="mine.length > MAX_SHOWN" class="dots__more">+{{ mine.length - MAX_SHOWN }}</span>
    </button>
    <Popover ref="pop" append-to="body">
      <TagPicker :selected="ids" :pinned="pinned" @toggle="toggle" @create="created" @pin="(on: boolean) => emit('pin', on)" />
    </Popover>
  </span>
</template>

<style scoped>
.dots {
  display: inline-flex;
  flex: none;
}
.dots__btn {
  display: inline-flex;
  align-items: center;
  min-width: 1.75rem;
  height: 1.75rem;
  padding: 0 0.3rem;
  border: none;
  border-radius: 999px;
  background: transparent;
  color: var(--p-text-muted-color);
  cursor: pointer;
  transition: background 0.15s ease;
}
.dots__btn:hover,
.dots__btn:focus-visible {
  background: color-mix(in srgb, var(--p-text-color) 8%, transparent);
  outline: none;
}
.dots__ring {
  width: 0.95rem;
  height: 0.95rem;
  border: 1.5px solid color-mix(in srgb, var(--p-text-color) 38%, transparent);
  border-radius: 999px;
  transition: border-color 0.15s ease, transform 0.15s ease;
}
.dots__btn--empty:hover .dots__ring {
  border-color: var(--p-primary-color);
  transform: scale(1.1);
}
.dots__dot {
  position: relative;
  width: 0.95rem;
  height: 0.95rem;
  border-radius: 999px;
  background: var(--c);
  box-shadow: 0 0 0 2px var(--p-content-background);
}
.dots__dot + .dots__dot {
  margin-inline-start: -0.38rem;
}
.dots__pin {
  font-size: 0.8rem;
  color: var(--p-primary-color);
  transform: rotate(-30deg);
}
.dots__pin + .dots__dot {
  margin-inline-start: 0.3rem;
}
.dots__more {
  margin-inline-start: 0.3rem;
  font-size: 0.68rem;
  font-weight: 600;
  font-variant-numeric: tabular-nums;
}
</style>
