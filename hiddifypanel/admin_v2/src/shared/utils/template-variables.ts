import type { TemplateVariable } from '@/core/api/generated'

/** A catalog row with a key of its own: the access path alone is not unique (e.g. `users` in two groups, twice). */
export type CatalogVariable = TemplateVariable & { key: string }

export function flattenTemplateVariableGroups(
  groups: Array<{ id?: string; label?: string; variables: TemplateVariable[] }>,
): CatalogVariable[] {
  return groups.flatMap((g, gi) =>
    (g.variables ?? []).map((v, i) => ({
      ...v,
      category: v.category ?? g.id,
      category_label: g.label,
      key: `${g.id ?? gi}#${i}`,
    })),
  )
}
