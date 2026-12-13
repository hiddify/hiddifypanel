import type { ToastPassThroughOptions } from 'primevue/toast'

type MessageProps = { props: { message?: { life?: number; closable?: boolean } } }

/**
 * The panel Toast's pass-through (AppToast): a toast that closes by itself gets `toast-timed` and its own life on its
 * close button (--toast-life), for the time ring (ToastCloseRing, _toast.scss). Set by each toast's own props as it
 * renders: no counter, no lookup in the page, no frame of delay.
 *
 * The close button is not autofocused (PrimeVue puts autofocus on it; our props come after it in the template, so they
 * win): a toast must not take the focus away from what the admin is doing, and Safari showed the first toast after a
 * page load with a focus ring (it counted that autofocus as a keyboard focus) and the next ones without.
 */
const timed = ({ props }: MessageProps) => !!props.message?.life && props.message.closable !== false

export const toastPt = {
  message: (o: MessageProps) => (timed(o) ? { class: 'toast-timed' } : {}),
  closeButton: (o: MessageProps) => ({ autofocus: false, ...(timed(o) ? { style: { '--toast-life': `${o.props.message!.life}ms` } } : {}) }),
} as unknown as ToastPassThroughOptions
