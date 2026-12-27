/**
 * Plugin windows declared in plugin.json (`adminActions[].ui`).
 *
 * The plugin describes the form, what the editor sends and how the answer is
 * shown; the admin renders it without knowing the plugin. See AdminActionUi
 * in @mdhaps/plugin-api for the manifest contract.
 */

/** A caption, or captions by interface language: { "en": "Copy", "ru": "Скопировать" } */
export type UiText = string | Record<string, string>;

export interface UiField {
  name: string;
  label: UiText;
  type?: 'text' | 'url' | 'textarea' | 'number' | 'select' | 'checkbox';
  options?: { value: string; label: UiText }[];
  default?: string | number | boolean;
  placeholder?: string;
  maxLength?: number;
  wide?: boolean;
}

export type UiResult =
  | { type: 'copy'; key: string; label?: UiText; format?: 'url' }
  | { type: 'download'; key: string; extension: string; mime?: string }
  | { type: 'text'; key: string; label?: UiText; apply?: boolean }
  | {
      type: 'list';
      key: string;
      item: string;
      heading?: UiText;
      empty?: UiText;
      more?: { key: string; text: UiText };
    };

export interface PluginUi {
  title?: UiText;
  submit?: UiText;
  fields?: UiField[];
  send?: Record<string, string>;
  requires?: { field: string; type?: string }[];
  result?: UiResult;
}

export function uiText(text: UiText | undefined, locale: string, fallback = ''): string {
  if (typeof text === 'string') return text || fallback;
  if (!text || typeof text !== 'object') return fallback;
  const own = (key: string) =>
    Object.prototype.hasOwnProperty.call(text, key) && typeof text[key] === 'string'
      ? text[key]
      : '';
  return (
    own(locale) || own('en') || Object.values(text).find((v) => typeof v === 'string') || fallback
  );
}

export type TemplatePart =
  | { kind: 'text'; text: string; strong: boolean }
  | { kind: 'value'; name: string; field: boolean; strong: boolean };

/** "{field:path}: {found} → **{preferred}**" → parts; `**` toggles emphasis */
export function parseTemplate(template: string): TemplatePart[] {
  const parts: TemplatePart[] = [];
  let strong = false;
  for (const chunk of template.split(/(\*\*|\{(?:field:)?[A-Za-z_][\w]*\})/)) {
    if (!chunk) continue;
    if (chunk === '**') strong = !strong;
    else if (chunk.startsWith('{') && chunk.endsWith('}')) {
      const field = chunk.startsWith('{field:');
      parts.push({ kind: 'value', name: chunk.slice(field ? 7 : 1, -1), field, strong });
    } else parts.push({ kind: 'text', text: chunk, strong });
  }
  return parts;
}

export type ListItem = Record<string, string>;

/**
 * Rows of a `list` result. The plugin answers with a list of flat objects, or
 * with a map ({ "title": ["{name}"] }) that becomes rows of { key, value }.
 * Returns null when the answer does not fit the template: a broken answer is
 * an error, never a half-shown report.
 */
export function listItems(
  data: unknown,
  parts: TemplatePart[],
  fieldLabels: Map<string, string>
): ListItem[] | null {
  const scalar = (value: unknown) =>
    typeof value === 'string' || typeof value === 'number'
      ? String(value)
      : Array.isArray(value) && value.every((v) => typeof v === 'string' || typeof v === 'number')
        ? value.join(', ')
        : null;
  let rows: unknown[];
  if (Array.isArray(data)) rows = data;
  else if (data && typeof data === 'object') {
    const map = data as Record<string, unknown>;
    // Known fields first, in editor order; the rest in the plugin's order
    const keys = [
      ...Array.from(fieldLabels.keys()).filter((key) =>
        Object.prototype.hasOwnProperty.call(map, key)
      ),
      ...Object.keys(map).filter((key) => !fieldLabels.has(key)),
    ];
    rows = keys
      .filter((key) => !(Array.isArray(map[key]) && (map[key] as unknown[]).length === 0))
      .map((key) => ({ key, value: map[key] }));
  } else return null;

  const items: ListItem[] = [];
  for (const row of rows) {
    if (!row || typeof row !== 'object') return null;
    const item: ListItem = {};
    for (const part of parts) {
      if (part.kind !== 'value') continue;
      const value = scalar((row as Record<string, unknown>)[part.name]);
      if (value === null || (part.field && !fieldLabels.has(value))) return null;
      item[part.name] = value;
    }
    items.push(item);
  }
  return items;
}
