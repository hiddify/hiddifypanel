import type { Directive } from 'vue'
import { attachTapHaptic } from '@/shared/utils/haptics'

/** `v-haptic` on a button: a light tap felt on a phone when it is pressed (shared/utils/haptics). */
const undo = new WeakMap<HTMLElement, () => void>()

/** `v-haptic` or `v-haptic="true"`: on; `v-haptic="false"`: off (a button of a list where only one is felt). */
function set(el: HTMLElement, on: unknown) {
  const active = undo.has(el)
  if (on === false && active) {
    undo.get(el)!()
    undo.delete(el)
  } else if (on !== false && !active) undo.set(el, attachTapHaptic(el))
}

export const vHaptic: Directive<HTMLElement, boolean | undefined> = {
  mounted(el, binding) {
    set(el, binding.value)
  },
  updated(el, binding) {
    set(el, binding.value)
  },
  beforeUnmount(el) {
    set(el, false)
  },
}
