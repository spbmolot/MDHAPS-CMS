import type { FieldDefinition, FieldType } from './contentTypes';
import type { TFunction } from './i18n';

export type FieldValues = Record<string, unknown>;
export type FieldErrors = Record<string, string>;
export const translatableTypes: FieldType[] = [
  'text',
  'textarea',
  'richtext',
  'object',
  'array',
  'blocks',
];

export function isObject(value: unknown): value is FieldValues {
  return value !== null && typeof value === 'object' && !Array.isArray(value);
}

export function itemFields(field: FieldDefinition, value: FieldValues) {
  return field.type === 'array'
    ? field.item?.children
    : field.block_types?.find((type) => type.name === value.type)?.children;
}

/** Scalar entries keep the list's name for link filtering. Only their index belongs in the path. */
export function scalarItem(field: FieldDefinition): FieldDefinition | undefined {
  const item = field.item;
  if (field.type !== 'array' || !item?.type || item.type === 'object') return;
  return { ...item, type: item.type, name: field.name, label: field.label, required: true };
}

/** Every new item owns its defaults. No form may mutate the shared schema. */
export function defaultValues(fields: FieldDefinition[]): FieldValues {
  const values: FieldValues = {};
  for (const field of fields) {
    if (field.default != null) {
      values[field.name] = structuredClone(field.default);
    } else if (!field.required) {
      continue;
    } else if (field.type === 'object') {
      values[field.name] = defaultValues(field.children ?? []);
    } else if (field.type === 'array' || field.type === 'blocks') {
      values[field.name] = [];
    } else if (field.type === 'boolean') {
      values[field.name] = false;
    } else if (field.type !== 'number') {
      values[field.name] = '';
    }
  }
  return values;
}

/** Walk known properties only. Unknown values survive edits but aren't sent to AI. */
export function walkFields(
  fields: FieldDefinition[],
  values: FieldValues,
  visit: (
    field: FieldDefinition,
    value: unknown,
    path: string,
    label: string,
    replace: (next: string) => void
  ) => void,
  prefix = '',
  labelPrefix = ''
) {
  for (const field of fields) {
    const path = prefix + field.name;
    const label = labelPrefix + field.label;
    const value = values[field.name];
    visit(field, value, path, label, (next) => {
      values[field.name] = next;
    });
    if (field.type === 'object' && isObject(value)) {
      walkFields(field.children ?? [], value, visit, path + '.', label + ' / ');
    }
    if ((field.type === 'array' || field.type === 'blocks') && Array.isArray(value)) {
      const scalar = scalarItem(field);
      value.forEach((item, index) => {
        if (scalar) {
          visit(scalar, item, `${path}.${index}`, `${label} / ${index + 1}`, (next) => {
            value[index] = next;
          });
        } else if (isObject(item)) {
          const block = field.block_types?.find((candidate) => candidate.name === item.type);
          const row = block ? `${index + 1}. ${block.label}` : String(index + 1);
          walkFields(
            block?.children ?? field.item?.children ?? [],
            item,
            visit,
            `${path}.${index}.`,
            `${label} / ${row} / `
          );
        }
      });
    }
  }
}

/** Required inputs inside collapsed cards are not in the DOM. Check the whole draft. */
export function requiredErrors(fields: FieldDefinition[], values: FieldValues, t: TFunction) {
  const errors: FieldErrors = {};
  walkFields(fields, values, (field, value, path) => {
    if (!field.required) return;
    if (
      value == null ||
      (typeof value === 'string' && !value.replace(/<p><\/p>/g, '').trim()) ||
      (Array.isArray(value) && !value.length) ||
      (isObject(value) && !Object.keys(value).length)
    ) {
      errors[path] = t('contentForm.requiredEmpty', { fields: field.label });
    }
  });
  return errors;
}

/** Clear a changed subtree (including stale indices after reordering) and its parents. */
export function clearFieldErrors(errors: FieldErrors, path: string): FieldErrors {
  if (!Object.keys(errors).length) return errors;
  return Object.fromEntries(
    Object.entries(errors).filter(
      ([key]) => key !== path && !key.startsWith(path + '.') && !path.startsWith(key + '.')
    )
  );
}

/** Show the full original text, including local links, alongside the translation. */
export function originalText(fields: FieldDefinition[], values: FieldValues) {
  const entries: { path: string; label: string; text: string }[] = [];
  walkFields(fields, values, (field, value, path, label) => {
    if (typeof value !== 'string' || !['text', 'textarea', 'richtext'].includes(field.type)) return;
    // Inline marks can split a placeholder or number; only block boundaries separate words.
    const text =
      field.type === 'richtext'
        ? value.replace(
            /<!--[\s\S]*?(?:-->|$)|<\/?([a-z][\w:-]*)(?=[\s/>])(?:[^<>"']|"[^"]*"|'[^']*')*>/gi,
            (_, tag?: string) =>
              !tag || /^(?:a|b|strong|em|i|span|u|s|del|mark|code|sub|sup)$/i.test(tag) ? '' : ' '
          )
        : value;
    if (text.trim()) entries.push({ path, label, text: text.trim() });
  });
  return entries;
}

/** Use the same whitelist in both directions. A generated key cannot change a link. */
function editableText(field: FieldDefinition, value: unknown): value is string {
  if (typeof value !== 'string' || !['text', 'textarea', 'richtext'].includes(field.type)) {
    return false;
  }
  return (
    !/(^|_)(url|href|src)$/i.test(field.name) &&
    !/^(?:[a-z][\w+.-]*:\S|\.{0,2}\/|#|www\.)/i.test(value.trim())
  );
}

/** Translation actions accept a flat dictionary. Keep identifiers, URLs and media local. */
export function translationText(fields: FieldDefinition[], values: FieldValues) {
  const text: Record<string, string> = {};
  walkFields(fields, values, (field, value, path) => {
    if (editableText(field, value)) {
      text[path] = value;
    }
  });
  return text;
}

export function applyTranslation(
  fields: FieldDefinition[],
  values: FieldValues,
  translated: FieldValues
) {
  const result = structuredClone(values);
  walkFields(fields, result, (field, current, path, _label, replace) => {
    const value = translated[path];
    if (typeof value === 'string' && editableText(field, current)) {
      replace(value);
    }
  });
  return result;
}
