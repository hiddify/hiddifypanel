import type { ToastPassThroughOptions } from 'primevue/toast'

type MessageProps = { props: { message?: { life?: number; closable?: boolean } } }

/**
 * The Toasts' pass-through (AppLayout, QuickSetupView): a toast that closes by itself gets `toast-timed` and its own
 * life on its close button (--toast-life), for the time ring (ToastCloseRing, _toast.scss). Set by each toast's own
 * props as it renders: no counter, no lookup in the page, no frame of delay.
 */
const timed = ({ props }: MessageProps) => !!props.message?.life && props.message.closable !== false

export const toastPt = {
  message: (o: MessageProps) => (timed(o) ? { class: 'toast-timed' } : {}),
  closeButton: (o: MessageProps) => (timed(o) ? { style: { '--toast-life': `${o.props.message!.life}ms` } } : {}),
} as unknown as ToastPassThroughOptions
