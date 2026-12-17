import { computed, ref, type Ref } from 'vue'

/**
 * A number field a user can't be saved without (traffic limit, package days), whose empty value would otherwise be
 * sent as 0: 0 GB or 0 days cuts the user off.
 *
 * - New user (`creating`): empty is "missing": the form shows it in red and does not save. The red waits until the
 *   field is left ("0" on the way to "0.5" is empty for a moment), or shows at once once a save was tried.
 * - Existing user: an emptied field gets its kept value back when it is left (and before saving). The kept value is
 *   the one the form opened with, a preset chip, or a number the field was left with: never a half-typed one
 *   (Backspace through 100 -> 10 -> 1 -> empty must not keep 1).
 * - "Left" means the focus went out of the whole control, not to its own unit switch or buttons (Tab).
 */
export function useRequiredNumber(model: Ref<number | null>, creating: Ref<boolean>, tried: Ref<boolean>) {
  const focused = ref(false)
  let kept: number | null = null

  const missing = computed(() => creating.value && model.value === null)
  const missingShown = computed(() => missing.value && (!focused.value || tried.value))

  /** A settled value (the form filled, a chip picked): what an emptied field goes back to. */
  function keep(value: number | null = model.value) {
    if (value !== null) kept = value
  }
  /** An existing user's emptied field: its kept value back. */
  function restore() {
    if (!creating.value && model.value === null) model.value = kept
  }
  function onFocusIn() {
    focused.value = true
  }
  function onFocusOut(event: FocusEvent) {
    const box = event.currentTarget as HTMLElement | null
    if (box && event.relatedTarget instanceof Node && box.contains(event.relatedTarget)) return
    focused.value = false
    restore()
    keep()
  }

  return { missing, missingShown, keep, restore, onFocusIn, onFocusOut }
}
