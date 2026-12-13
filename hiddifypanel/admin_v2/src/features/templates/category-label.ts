import { useI18n } from 'vue-i18n'
import { templateCategoryName } from '@/shared/utils/protocols'

/** A template category in the panel's language (template.categories.*), the plain name for one without its own text. */
export function useTemplateCategoryLabel() {
  const { t, te } = useI18n()
  return (category: string) => {
    const key = `template.categories.${category}`
    return te(key) || te(key, 'en') ? t(key) : templateCategoryName(category)
  }
}
