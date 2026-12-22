export interface ParsedApiError {
  code?: string;
  message: string;
  fieldErrors: Record<string, string>;
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return value !== null && typeof value === 'object' && !Array.isArray(value);
}

function scalarMessage(value: unknown): string | undefined {
  if (typeof value === 'string' && value.trim()) return value;
  if (typeof value === 'number' || typeof value === 'boolean') return String(value);
  return undefined;
}

function fieldFromLocation(location: unknown): string | undefined {
  const parts = Array.isArray(location)
    ? location
    : typeof location === 'string'
      ? location.split('.')
      : [];

  const fieldsIndex = parts.findIndex((part) => part === 'fields');
  if (fieldsIndex >= 0 && typeof parts[fieldsIndex + 1] === 'string') {
    return parts.slice(fieldsIndex + 1).join('.');
  }

  const skipped = new Set(['body', 'query', 'path']);
  for (let index = parts.length - 1; index >= 0; index -= 1) {
    const part = parts[index];
    if (typeof part === 'string' && part && !skipped.has(part)) return part;
  }
  return undefined;
}

function issueFrom(
  value: Record<string, unknown>,
  defaultField?: string
): { field?: string; message: string } | null {
  const message =
    scalarMessage(value.msg) ??
    scalarMessage(value.message) ??
    scalarMessage(value.error) ??
    scalarMessage(value.detail);
  if (!message) return null;

  const field =
    scalarMessage(value.field) ??
    scalarMessage(value.name) ??
    fieldFromLocation(value.loc ?? value.path) ??
    defaultField;
  return { field, message };
}

function addIssue(
  fieldErrors: Record<string, string>,
  messages: string[],
  message: string,
  field?: string
) {
  const cleanMessage = message.trim();
  if (!cleanMessage) return;

  if (!field) {
    messages.push(cleanMessage);
    return;
  }

  const existing = fieldErrors[field];
  fieldErrors[field] = existing ? `${existing}; ${cleanMessage}` : cleanMessage;
  messages.push(`${field}: ${cleanMessage}`);
}

function collectDetail(
  value: unknown,
  fieldErrors: Record<string, string>,
  messages: string[],
  defaultField?: string
) {
  const direct = scalarMessage(value);
  if (direct) {
    addIssue(fieldErrors, messages, direct, defaultField);
    return;
  }

  if (Array.isArray(value)) {
    for (const item of value) collectDetail(item, fieldErrors, messages, defaultField);
    return;
  }
  if (!isRecord(value)) return;

  const looksLikeIssue =
    scalarMessage(value.msg) !== undefined ||
    scalarMessage(value.message) !== undefined ||
    scalarMessage(value.error) !== undefined ||
    value.loc !== undefined ||
    value.path !== undefined ||
    value.field !== undefined;
  if (looksLikeIssue) {
    const issue = issueFrom(value, defaultField);
    if (issue) addIssue(fieldErrors, messages, issue.message, issue.field);
  }

  const nestedFields = value.fields;
  const hasNestedFields = Array.isArray(nestedFields) || isRecord(nestedFields);
  for (const key of ['errors', 'field_errors', 'fieldErrors', 'fields']) {
    const nested = value[key];
    if (Array.isArray(nested) || isRecord(nested)) {
      collectDetail(nested, fieldErrors, messages);
    }
  }

  if (defaultField || looksLikeIssue) return;

  for (const [field, nestedValue] of Object.entries(value)) {
    if (field === 'fields' && hasNestedFields) continue;
    if (
      ['message', 'msg', 'error', 'detail', 'errors', 'field_errors', 'fieldErrors'].includes(field)
    ) {
      continue;
    }
    collectDetail(nestedValue, fieldErrors, messages, field);
  }
}

export function parseApiErrorDetail(detail: unknown, fallback: string): ParsedApiError {
  const fieldErrors: Record<string, string> = {};
  const messages: string[] = [];
  collectDetail(detail, fieldErrors, messages);

  return {
    code: isRecord(detail) && typeof detail.code === 'string' ? detail.code : undefined,
    message: Array.from(new Set(messages)).filter(Boolean).join('; ') || fallback,
    fieldErrors,
  };
}

export async function parseApiErrorResponse(
  response: Response,
  fallback: string
): Promise<ParsedApiError> {
  const data: unknown = await response.json().catch(() => null);
  if (isRecord(data) && 'detail' in data) {
    return parseApiErrorDetail(data.detail, fallback);
  }
  return { message: fallback, fieldErrors: {} };
}
