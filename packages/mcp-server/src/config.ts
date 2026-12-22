export interface MdhapsMcpConfig {
  apiUrl: string;
  apiKey: string;
  timeoutMs: number;
  maxResponseBytes: number;
}

export class ConfigError extends Error {
  constructor(message: string) {
    super(message);
    this.name = 'ConfigError';
  }
}

const DEFAULT_TIMEOUT_MS = 10_000;
const MAX_TIMEOUT_MS = 10 * 60 * 1000;
const DEFAULT_MAX_RESPONSE_BYTES = 5 * 1024 * 1024;

/**
 * Users may pass either the API origin (https://cms.example.com) or the full
 * API base (https://cms.example.com/api).
 */
export function normalizeApiUrl(value: string): string {
  let url: URL;
  try {
    url = new URL(value.trim());
  } catch {
    throw new ConfigError('MDHAPS_API_URL must be a valid absolute http(s) URL');
  }

  if (url.protocol !== 'http:' && url.protocol !== 'https:') {
    throw new ConfigError('MDHAPS_API_URL must use the http or https protocol');
  }
  if (url.username || url.password) {
    throw new ConfigError('MDHAPS_API_URL must not contain credentials');
  }
  if (url.search || url.hash) {
    throw new ConfigError('MDHAPS_API_URL must not contain a query string or fragment');
  }

  let pathname = url.pathname.replace(/\/+$/, '');
  if (!pathname.endsWith('/api')) {
    pathname = `${pathname}/api`;
  }
  url.pathname = pathname;

  return url.toString().replace(/\/+$/, '');
}

function parsePositiveInteger(
  rawValue: string | undefined,
  defaultValue: number,
  name: string
): number {
  if (rawValue === undefined || rawValue.trim() === '') {
    return defaultValue;
  }
  if (!/^\d+$/.test(rawValue.trim())) {
    throw new ConfigError(`${name} must be a positive integer`);
  }
  const value = Number.parseInt(rawValue.trim(), 10);
  if (!Number.isSafeInteger(value) || value < 1) {
    throw new ConfigError(`${name} must be a positive integer`);
  }
  return value;
}

function parseTimeout(rawValue: string | undefined): number {
  const timeoutMs = parsePositiveInteger(rawValue, DEFAULT_TIMEOUT_MS, 'MDHAPS_API_TIMEOUT_MS');
  if (timeoutMs > MAX_TIMEOUT_MS) {
    throw new ConfigError(
      `MDHAPS_API_TIMEOUT_MS must be a positive integer from 1 to ${MAX_TIMEOUT_MS} milliseconds`
    );
  }
  return timeoutMs;
}

function parseMaxResponseBytes(rawValue: string | undefined): number {
  const maxResponseBytes = parsePositiveInteger(
    rawValue,
    DEFAULT_MAX_RESPONSE_BYTES,
    'MDHAPS_API_MAX_RESPONSE_BYTES'
  );
  return maxResponseBytes;
}

export function loadConfig(env: NodeJS.ProcessEnv = process.env): MdhapsMcpConfig {
  const missing: string[] = [];
  const rawApiUrl = env.MDHAPS_API_URL?.trim();
  const rawApiKey = env.MDHAPS_API_KEY?.trim();

  if (!rawApiUrl) missing.push('MDHAPS_API_URL');
  if (!rawApiKey) missing.push('MDHAPS_API_KEY');

  if (missing.length > 0) {
    throw new ConfigError(
      `Missing required environment variable${missing.length === 1 ? '' : 's'}: ${missing.join(
        ', '
      )}. Set them before starting mdhaps-mcp-server.`
    );
  }

  return {
    apiUrl: normalizeApiUrl(rawApiUrl as string),
    apiKey: rawApiKey as string,
    timeoutMs: parseTimeout(env.MDHAPS_API_TIMEOUT_MS),
    maxResponseBytes: parseMaxResponseBytes(env.MDHAPS_API_MAX_RESPONSE_BYTES),
  };
}
