import { apiFetch } from '@/lib/api';
import { parseApiErrorResponse } from '@/lib/apiError';

export type Text = Record<string, string>;
export type Option = { value: string; label: Text };
export const fieldTypes = [
  'text',
  'email',
  'tel',
  'textarea',
  'select',
  'checkbox',
  'file',
  'service',
  'specialist',
] as const;
export type FieldType = (typeof fieldTypes)[number];
export type Field = {
  key: string;
  type: FieldType;
  label: Text;
  required: boolean;
  options: Option[];
  condition: { field: string; value: string } | null;
};
export const channels = ['email', 'telegram', 'crm'] as const;
export type Channel = (typeof channels)[number];
export type FormInput = {
  slug: string;
  title: Text;
  description: Text;
  submit_label: Text;
  fields: Field[];
  published: boolean;
  channels: Channel[];
};
export type Form = FormInput & {
  id: string;
  version: number;
  views: number;
  submissions: number;
  counts: Partial<Record<Status, number>>;
};
export type Catalog = { forms: Form[]; blocked_forms?: string[]; available_channels: Channel[] };
export const statuses = ['new', 'in_progress', 'won', 'lost', 'spam'] as const;
export type Status = (typeof statuses)[number];
type Offer = {
  title: string;
  duration: string;
  version: number;
  translation_version: number | null;
  previous?: Offer;
};
export type Lead = {
  id: string;
  form_id: string;
  form_title: Text;
  locale: string;
  status: Status;
  note: string;
  created_at: string;
  version: number;
  form_version: number;
  consent_at: string;
  values: Record<string, string>;
  fields: (Field & { offer?: Offer })[];
  files: { id: string; key: string; name: string; size: number }[];
  deliveries: {
    channel: Channel;
    status: 'pending' | 'sent' | 'failed' | 'reconcile';
    attempts: number;
  }[];
  history: { at: string; actor_id: string | null; status: Status; note: string }[];
};
export type InboxData = { items: Lead[]; total: number };
export function localized(map: Text, locale: string) {
  return map[locale] || map.ru || map.en || Object.values(map).find(Boolean) || '';
}

export function localizedChange(original: Text, locale: string, value: string) {
  const result = { ...original };
  if (value.trim()) result[locale] = value;
  else delete result[locale];
  return result;
}
export const dateLabel = (date: string, locale: string) =>
  new Date(date).toLocaleString(locale, { dateStyle: 'medium', timeStyle: 'short' });
export const leadPath = (id: string) => '/api/leads/' + encodeURIComponent(id);
export class RequestError extends Error {
  constructor(
    readonly status: number,
    message: string
  ) {
    super(message);
  }
}

export async function api<T>(
  path: string,
  init?: { method?: string; body?: object; signal?: AbortSignal }
): Promise<T> {
  const response = await apiFetch(path, {
    method: init?.method,
    signal: init?.signal,
    ...(init?.body && {
      body: JSON.stringify(init.body),
      headers: { 'Content-Type': 'application/json' },
    }),
  });
  if (!response.ok) {
    const { code, message } = await parseApiErrorResponse(response, '');
    throw new RequestError(response.status, code || message);
  }
  return response.status === 204 ? (undefined as T) : response.json();
}

export function errorText(
  error: unknown,
  l: {
    conflict: string;
    failedAction: string;
    catalogEmpty: string;
    unavailable: string;
    invalid: string;
  }
) {
  if (error instanceof RequestError) {
    if (error.status === 409) return l.conflict;
    if (error.message === 'catalog_empty') return l.catalogEmpty;
    if (error.message === 'channel_unavailable') return l.unavailable;
    if (error.status === 422) return l.invalid;
  }
  return l.failedAction;
}

export function newPosition(fields: Field[], from: number, to: number) {
  const next = fields.slice();
  if (from === to || from < 0 || to < 0 || from >= next.length || to >= next.length) return fields;
  const [moved] = next.splice(from, 1);
  next.splice(to, 0, moved);
  return next.every(
    (field, i) =>
      !field.condition || next.slice(0, i).some((parent) => parent.key === field.condition?.field)
  )
    ? next
    : null;
}

export function newKey(type: FieldType, fields: Field[]) {
  let key: string = type;
  let index = 1;
  while (fields.some((field) => field.key === key)) key = type + '_' + ++index;
  return key;
}
