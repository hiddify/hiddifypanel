import { ref } from 'vue'
import { i18n } from '@/core/i18n'
import { templateVariablesApi, type TemplateVariableGroup } from '@/core/api/generated'
import { flattenTemplateVariableGroups, type CatalogVariable } from '@/shared/utils/template-variables'

/*
 * The template-variable catalog, shared by the Template Variables page and the editor's "Insert variable" dialog.
 * The names come first (fast); the current values (they read the database) follow in a second request and are
 * merged in by each row's key, so two rows with the same access path (e.g. `users`) keep their own value.
 */
const groups = ref<TemplateVariableGroup[]>([])
const variables = ref<CatalogVariable[]>([])
const loading = ref(false)
const loadingValues = ref(false)
const loadFailed = ref(false)
const valuesFailed = ref(false)

/** The panel language the catalog was loaded in (the server writes labels and descriptions in it). */
let loadedLocale: string | null = null
let namesPromise: Promise<void> | null = null
/** Each load gets a number: answers of an older load (a quick second Reload) are dropped, failures too. */
let generation = 0

const currentLocale = () => (i18n.global.locale as unknown as { value: string }).value

/** Rows of `next` take the value of the same row in `previous` (same key and access path), if it has one. */
function withValues(next: CatalogVariable[], previous: CatalogVariable[]): CatalogVariable[] {
  const byKey = new Map(previous.map((v) => [v.key, v]))
  return next.map((v) => {
    const match = byKey.get(v.key)
    return match && match.access === v.access && match.value !== undefined ? { ...v, value: match.value } : v
  })
}

/**
 * Loads the catalog unless it is already there in this language with its values; `force` always loads (the page,
 * Reload). The old values stay on screen until the new ones arrive, and stay if the new ones fail.
 */
function load(force = false): Promise<void> {
  const fresh = loadedLocale === currentLocale() && !loadFailed.value && !valuesFailed.value
  if (!force && fresh) return Promise.resolve()
  if (!force && namesPromise) return namesPromise
  const gen = ++generation
  const locale = currentLocale()
  loading.value = true
  loadingValues.value = true
  loadFailed.value = false
  valuesFailed.value = false

  const names = templateVariablesApi.list().then((res) => {
    if (gen !== generation) return
    groups.value = res.groups
    // a new language: other labels, the old values still fit (same keys)
    variables.value = withValues(flattenTemplateVariableGroups(res.groups), variables.value)
    loadedLocale = locale
  })
  const current = (namesPromise = names.then(
    () => {
      if (gen !== generation) return
      loading.value = false
      namesPromise = null
    },
    () => {
      if (gen !== generation) return
      loading.value = false
      loadingValues.value = false
      loadFailed.value = true
      namesPromise = null
    },
  ))

  Promise.all([names, templateVariablesApi.list({ values: true })])
    .then(([, res]) => {
      if (gen !== generation) return
      // the new answer replaces every value (a row it gives none to has none now)
      const byKey = new Map(flattenTemplateVariableGroups(res.groups).map((v) => [v.key, v]))
      variables.value = variables.value.map((v) => {
        const match = byKey.get(v.key)
        return { ...v, value: match && match.access === v.access ? match.value : undefined }
      })
      loadingValues.value = false
    })
    .catch(() => {
      if (gen !== generation || loadFailed.value) return
      valuesFailed.value = true
      loadingValues.value = false
    })

  return current
}

export function useTemplateVariableCatalog() {
  return { groups, variables, loading, loadingValues, loadFailed, valuesFailed, load }
}
