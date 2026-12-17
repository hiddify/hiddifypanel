import { computed, ref, toValue, watch, type MaybeRefOrGetter, type Ref } from 'vue'
import { leftControl } from '@/shared/utils/focus'

/**
 * A number field a user can't be saved without (traffic limit, package days), whose empty value would otherwise be
 * sent as 0: 0 GB or 0 days cuts the user off.
 *
 * - New user (`creating`): empty is "missing": the form shows it in red and does not save. The red waits until the
 *   field is left ("0" on the way to "0.5" is empty for a moment); a save tried with it empty (`showNow`) shows it at
 *   once, until the value changes again.
 * - Existing user: an emptied field gets its kept value back when it is left (and before saving). The kept value is
 *   a settled one: the value the form opened with, a chip, the − / + buttons or the unit switch (anything that
 *   changes it while the field is not being typed in), or a number the field was left with; never a half-typed one
 *   (Backspace through 100 -> 10 -> 1 -> empty must not keep 1).
 */
export function useRequiredNumber(model: Ref<number | null>, creating: MaybeRefOrGetter<boolean>) {
  const focused = ref(false)
  const forced = ref(false)
  let kept: number | null = null

  const missing = computed(() => toValue(creating) && model.value === null)
  const missingShown = computed(() => missing.value && (!focused.value || forced.value))

  watch(model, (value) => {
    forced.value = false
    if (!focused.value && value !== null) kept = value
  })

  /** A settled value (the form filled): what an emptied field goes back to. */
  function keep(value: number | null = model.value) {
    if (value !== null) kept = value
  }
  /** An existing user's emptied field: its kept value back. */
  function restore() {
    if (!toValue(creating) && model.value === null) model.value = kept
  }
  /** A save was tried: show a missing value at once, even in the focused field. */
  function showNow() {
    forced.value = missing.value
  }
  /** The form opened again: no focus or forced red left over from the last time (the dialog stays mounted, and a
   *  close with the focus inside sends no focusout). */
  function reset() {
    focused.value = false
    forced.value = false
  }
  function onFocusIn() {
    focused.value = true
  }
  function onFocusOut(event: FocusEvent) {
    if (!leftControl(event)) return
    focused.value = false
    restore()
    keep()
  }

  return { focused, missing, missingShown, keep, restore, showNow, reset, onFocusIn, onFocusOut }
}
