import { useI18n } from 'vue-i18n'
import { sideName } from '@/shared/utils/protocols'

/** A base config's side in the panel's language (baseConfig.sides.*), the plain name for a side without its own text. */
export function useSideLabel() {
  const { t, te } = useI18n()
  return (side: string) => {
    const key = `baseConfig.sides.${side}`
    return te(key) || te(key, 'en') ? t(key) : sideName(side)
  }
}
