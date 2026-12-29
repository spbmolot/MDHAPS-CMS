export type Locale = 'en' | 'ru' | 'zh' | 'es' | 'fr' | 'de' | 'pt' | 'ja' | 'ar' | 'hi';
type Localized = Record<string, string>;
export type Offer = {
  token: string;
  duration: string;
  title: string;
  content_id: string;
  version: number;
  translation_version: number | null;
  previous?: Offer;
};

export type Option = {
  unavailable?: boolean;
  value: string;
  label: Localized;
  specialist?: string | null;
  offer?: Offer;
};
export type CatalogPage = { options: Option[]; has_more: boolean; next_cursor: string | null };
export type Field = {
  key: string;
  type:
    | 'text'
    | 'email'
    | 'tel'
    | 'textarea'
    | 'select'
    | 'checkbox'
    | 'file'
    | 'service'
    | 'specialist';
  label: Localized;
  required: boolean;
  options: Option[];
  has_more?: boolean;
  next_cursor?: string | null;
  selected?: string | null;
  condition: { field: string; value: string } | null;
};
export type Definition = {
  slug: string;
  title: Localized;
  description: Localized;
  submit_label: Localized;
  fields: Field[];
  version: number;
  canContact?: boolean;
};
export type Prefill = {
  service?: string | string[];
  specialist?: string | string[];
  offer?: string | string[];
};

export function missingChoices(field: Field) {
  return (
    field.required &&
    (field.type === 'specialist' || field.type === 'service') &&
    !field.has_more &&
    !field.options.some((item) => !item.unavailable)
  );
}

export function selectedOffer(field: Field, value: string) {
  if ((field.type !== 'service' && field.type !== 'specialist') || !value) return undefined;
  return field.options.find((option) => option.value === value)?.offer;
}

export function localized(text: Localized, locale: Locale) {
  return text[locale] || text.ru || text.en || Object.values(text).find(Boolean) || '';
}

// Conditions may only reference an earlier select or checkbox. A hidden field
// cannot activate its children, even if it had a value before the change.
export function visibleFields(fields: Field[], choices: Record<string, string>) {
  const visible = new Set<string>();
  return fields.filter(({ key, condition }) => {
    if (
      condition &&
      (!visible.has(condition.field) || choices[condition.field] !== condition.value)
    )
      return false;
    visible.add(key);
    return true;
  });
}

function allowed(field: Field, value: unknown) {
  return field.options.find((option) => option.value === value && !option.unavailable)?.value || '';
}

// Only published service and specialist slugs can be supplied via a link.
// Free text and consent must never come from the URL.
export function initialChoices(fields: Field[], query: Prefill) {
  const service = fields.find((f) => f.type === 'service');
  const specialist = fields.find((f) => f.type === 'specialist');
  const choices: Record<string, string> = {};
  for (const field of fields) {
    if (field.type === 'checkbox') choices[field.key] = 'false';
  }
  if (service) choices[service.key] = allowed(service, service.selected || query.service);
  if (specialist) {
    const suggestion = service?.options.find((o) => o.value === choices[service.key])?.specialist;
    choices[specialist.key] =
      allowed(specialist, specialist.selected || query.specialist) ||
      allowed(specialist, suggestion);
  }
  return choices;
}

export function choose(
  fields: Field[],
  previous: Record<string, string>,
  field: Field,
  value: string
) {
  const next = { ...previous, [field.key]: value };
  const visible = visibleFields(fields, next);
  if (field.type === 'service') {
    const specialist = visible.find((f) => f.type === 'specialist');
    const suggested = field.options.find((o) => o.value === value)?.specialist;
    if (specialist && suggested)
      next[specialist.key] = allowed(specialist, suggested) || next[specialist.key];
  }
  for (const hidden of fields) {
    if (visible.includes(hidden)) continue;
    if (hidden.type === 'checkbox') next[hidden.key] = 'false';
    else delete next[hidden.key];
  }
  return next;
}
