import { useI18n } from 'vue-i18n'
import { useConfirm } from 'primevue/useconfirm'

/**
 * "Discard changes?" before unsaved edits go (closing an editor sheet, Duplicate, Import): resolves true when the user
 * chose Discard; Keep Editing, Esc or a tap outside: false. `message` says what is not saved.
 */
export function useDiscardConfirm() {
  const { t } = useI18n()
  const confirm = useConfirm()
  return (message: string): Promise<boolean> =>
    new Promise((resolve) => {
      let answered = false
      const answer = (ok: boolean) => {
        if (answered) return
        answered = true
        resolve(ok)
      }
      confirm.require({
        header: t('editorSheet.discardTitle'),
        message,
        icon: 'pi pi-exclamation-triangle',
        defaultFocus: 'reject',
        rejectProps: { label: t('editorSheet.keepEditing'), severity: 'secondary', outlined: true },
        acceptProps: { label: t('editorSheet.discard'), severity: 'danger' },
        accept: () => answer(true),
        reject: () => answer(false),
        onHide: () => answer(false),
      })
    })
}
