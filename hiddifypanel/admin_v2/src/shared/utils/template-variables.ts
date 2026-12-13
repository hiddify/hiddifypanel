import type { TemplateVariable } from '@/core/api/generated'

/**
 * A catalog row with a key of its own: the access path alone is not unique (e.g. `users` in two groups, twice).
 * The key is group + access path + a counter for repeats of that path, so it stays the same when the panel
 * adds or removes other variables.
 */
export type CatalogVariable = TemplateVariable & { key: string }

export function flattenTemplateVariableGroups(
  groups: Array<{ id?: string; label?: string; variables: TemplateVariable[] }>,
): CatalogVariable[] {
  return groups.flatMap((g, gi) => {
    const seen = new Map<string, number>()
    return (g.variables ?? []).map((v) => {
      const n = seen.get(v.access) ?? 0
      seen.set(v.access, n + 1)
      return {
        ...v,
        category: v.category ?? g.id,
        category_label: g.label,
        key: `${g.id ?? gi}:${v.access}#${n}`,
      }
    })
  })
}
