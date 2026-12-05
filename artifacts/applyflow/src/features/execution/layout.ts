import type { StepDefinitionView } from '@workspace/api-client-react';

export const COL_W = 250;
export const ROW_H = 104;

/** Stable layered positions derived only from the backend definition (longest dependency path = column). */
export function computeLayout(definition: Pick<StepDefinitionView, 'step_key' | 'dependencies'>[]): Record<string, { x: number; y: number; depth: number }> {
  const keys = new Set(definition.map((d) => d.step_key));
  const byKey = new Map(definition.map((d) => [d.step_key, d]));
  const depth = new Map<string, number>();
  const visiting = new Set<string>();
  const dfs = (k: string): number => {
    if (depth.has(k)) return depth.get(k)!;
    if (visiting.has(k)) return 0; // cycle guard
    visiting.add(k);
    const deps = (byKey.get(k)?.dependencies ?? []).filter((d) => keys.has(d));
    const d = deps.length ? Math.max(...deps.map(dfs)) + 1 : 0;
    visiting.delete(k);
    depth.set(k, d);
    return d;
  };
  definition.forEach((d) => dfs(d.step_key));
  const rows = new Map<number, number>();
  const out: Record<string, { x: number; y: number; depth: number }> = {};
  for (const d of definition) {
    const col = depth.get(d.step_key) ?? 0;
    const row = rows.get(col) ?? 0;
    rows.set(col, row + 1);
    out[d.step_key] = { x: col * COL_W, y: row * ROW_H, depth: col };
  }
  return out;
}
