import { ref } from 'vue'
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
const valuesFailed = ref(false)

let loaded = false
let namesPromise: Promise<void> | null = null
/** Each load gets a number: answers of an older load (a quick second Reload) are dropped. */
let generation = 0

function mergeValues(valueGroups: TemplateVariableGroup[]) {
  const byKey = new Map<string, CatalogVariable>()
  for (const v of flattenTemplateVariableGroups(valueGroups)) byKey.set(v.key, v)
  variables.value = variables.value.map((v) => {
    const match = byKey.get(v.key)
    // the same catalog in the same order; a row that moved (panel updated in between) keeps no value
    return match && match.access === v.access && match.value !== undefined ? { ...v, value: match.value } : v
  })
}

function load(force = false): Promise<void> {
  if (!force && loaded) return Promise.resolve()
  if (!force && namesPromise) return namesPromise
  const gen = ++generation
  loading.value = true
  loadingValues.value = true
  valuesFailed.value = false

  const names = templateVariablesApi.list().then((res) => {
    if (gen !== generation) return
    groups.value = res.groups
    variables.value = flattenTemplateVariableGroups(res.groups)
    loaded = true
  })
  const current = (namesPromise = names.finally(() => {
    if (gen !== generation) return
    loading.value = false
    namesPromise = null
  }))

  Promise.all([names, templateVariablesApi.list({ values: true })])
    .then(([, withValues]) => {
      if (gen === generation) mergeValues(withValues.groups)
    })
    .catch(() => {
      if (gen === generation) valuesFailed.value = true
    })
    .finally(() => {
      if (gen === generation) loadingValues.value = false
    })

  return current
}

export function useTemplateVariableCatalog() {
  return { groups, variables, loading, loadingValues, valuesFailed, load }
}
