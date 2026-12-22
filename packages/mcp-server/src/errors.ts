export type ApiScope = 'read:content' | 'read:search' | '*';

export class ApiError extends Error {
  readonly status: number;
  readonly requiredScope?: ApiScope;

  constructor(message: string, status: number, requiredScope?: ApiScope) {
    super(message);
    this.name = 'ApiError';
    this.status = status;
    this.requiredScope = requiredScope;
  }
}

export function redactSecret(value: string, secret: string): string {
  if (!secret) return value;
  return value.split(secret).join('[redacted-api-key]');
}
