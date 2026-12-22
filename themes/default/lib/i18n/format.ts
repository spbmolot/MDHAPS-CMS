/**
 * Fill `{placeholder}` holes in a dictionary string. Unknown placeholders
 * are left as-is — a missing variable must never crash a render.
 */
export function format(template: string, vars: Record<string, string | number>): string {
  return template.replace(/\{(\w+)\}/g, (match, key: string) =>
    key in vars ? String(vars[key]) : match
  );
}
