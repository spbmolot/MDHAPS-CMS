import type { ContentTypeResponse } from './generate.js';

export class CodegenError extends Error {
  constructor(
    message: string,
    readonly status?: number
  ) {
    super(message);
    this.name = 'CodegenError';
  }
}

/**
 * Fetches content types from GET {api-url}/api/content-types.
 * The API key is sent as X-API-Key and is never included in errors or logs.
 */
export async function fetchContentTypes(
  apiUrl: string,
  apiKey: string,
  fetchImpl: typeof fetch = fetch
): Promise<ContentTypeResponse[]> {
  // Accept both `http://host:8020` and `http://host:8020/api` forms
  let base = apiUrl.replace(/\/+$/, '');
  if (base.endsWith('/api')) base = base.slice(0, -'/api'.length);
  const url = `${base}/api/content-types`;

  let response: Response;
  try {
    response = await fetchImpl(url, {
      headers: { 'X-API-Key': apiKey, Accept: 'application/json' },
    });
  } catch (error) {
    const reason = error instanceof Error ? error.message : String(error);
    throw new CodegenError(`Cannot reach the MDHAPS API at ${base}. Is it running? (${reason})`);
  }

  if (response.status === 401 || response.status === 403) {
    throw new CodegenError(
      `Authentication failed (${response.status}). Check --api-key / MDHAPS_API_KEY: ` +
        'the key must be valid and carry content_types:read or read:content.',
      response.status
    );
  }
  if (!response.ok) {
    throw new CodegenError(
      `API request failed: GET ${url} returned ${response.status} ${response.statusText}`,
      response.status
    );
  }

  let body: unknown;
  try {
    body = await response.json();
  } catch {
    throw new CodegenError(`API at ${base} returned a non-JSON response for /api/content-types`);
  }
  if (!Array.isArray(body)) {
    throw new CodegenError(`Unexpected /api/content-types response shape: expected an array`);
  }
  return body as ContentTypeResponse[];
}
