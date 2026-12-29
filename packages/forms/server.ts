import { missingChoices, type Definition, type Locale, type Prefill } from './schema';

const validSlug = /^[a-z0-9][a-z0-9-]{0,62}$/;

// The Studio content API can differ from the profile API. Read the runtime
// override on every request, including POSTs from a locally hosted theme.
function api() {
  const base = (process.env.MDHAPS_API_URL || process.env.NEXT_PUBLIC_API_URL || '')
    .replace(/\/+$/, '')
    .replace(/\/api$/, '');
  return (base || 'http://localhost:8020') + '/api';
}

function endpoint(slug: string) {
  return api() + '/public/forms/' + encodeURIComponent(slug);
}

export async function readForm(
  slug: string,
  locale: Locale,
  { offer, linkService, service, specialist }: Prefill & { linkService?: string } = {}
): Promise<Definition | null> {
  if (!validSlug.test(slug)) return null;
  const params = new URLSearchParams({ locale });
  if (linkService !== undefined) params.set('link_service', linkService);
  for (const [key, slug] of Object.entries({ service, specialist })) {
    if (typeof slug === 'string' && slug && !slug.includes('\0') && Array.from(slug).length <= 255)
      params.set(key, slug);
  }
  if (typeof offer === 'string' && /^[a-zA-Z0-9_.-]{1,8192}$/.test(offer))
    params.set('offer', offer);
  const response = await fetch(endpoint(slug) + '?' + params, {
    cache: 'no-store',
    redirect: 'error',
    signal: AbortSignal.timeout(5000),
  });
  if (response.status === 404) return null;
  if (!response.ok) throw new Error('Form HTTP ' + response.status);
  const form: Definition = await response.json();
  if (linkService === undefined && slug !== 'contact' && form.fields.some(missingChoices)) {
    const contact = await readForm('contact', locale).catch(() => null);
    form.canContact = !!contact && !contact.fields.some(missingChoices);
  }
  return form;
}

// Both themes expose the same anonymous catalogue, including in standalone mode.
// Build the query explicitly. Calls must never forward browser credentials.
export async function getOptions(
  request: Request,
  { slug, action }: { slug: string; action: string }
) {
  if (!validSlug.test(slug) || action !== 'options') return new Response(null, { status: 404 });
  const source = new URL(request.url).searchParams;
  const params = new URLSearchParams();
  for (const [key, limit] of Object.entries({
    locale: 2,
    kind: 10,
    version: 10,
    q: 100,
    cursor: 4096,
    selected: 255,
  })) {
    const value = source.get(key);
    if (value === null) continue;
    if (Array.from(value).length > limit) return new Response(null, { status: 422 });
    params.set(key, value);
  }
  try {
    const response = await fetch(endpoint(slug) + '/options?' + params, {
      cache: 'no-store',
      redirect: 'error',
      credentials: 'omit',
      signal: AbortSignal.timeout(8000),
    });
    return new Response(response.body, {
      status: response.status,
      headers: { 'Content-Type': 'application/json', 'Cache-Control': 'no-store' },
    });
  } catch {
    return new Response(null, { status: 502 });
  }
}

// In production the reverse proxy forwards /api to the CMS directly.
// Standalone themes expose only anonymous endpoints. Never pass along
// cookies, authorization, arbitrary caller headers or a redirect target.
export async function postForm(
  request: Request,
  { slug, action }: { slug: string; action: string }
) {
  if (!validSlug.test(slug) || !['view', 'field', 'submit'].includes(action)) {
    return new Response(null, { status: 404 });
  }
  const contentType = request.headers.get('content-type') || '';
  const media = contentType.split(';')[0].toLowerCase().trim();
  if (media !== (action === 'submit' ? 'multipart/form-data' : 'application/json')) {
    return new Response(null, { status: 415 });
  }
  const limit = action === 'submit' ? 11 * 1024 * 1024 : 2048;
  return forward(request, endpoint(slug) + '/' + action, limit, contentType);
}

export async function collect(request: Request) {
  // Like forms, use the site's runtime content API, not the account API
  // or a URL captured when the theme was built.
  return forward(request, api() + '/analytics/collect', 4096, 'text/plain');
}

async function forward(request: Request, url: string, limit: number, contentType: string) {
  if (!request.body) return new Response(null, { status: 400 });
  if (Number(request.headers.get('content-length')) > limit)
    return new Response(null, { status: 413 });
  try {
    const reader = request.body.getReader();
    const chunks: Uint8Array[] = [];
    let size = 0;
    for (;;) {
      const { value, done } = await reader.read();
      if (done) break;
      size += value.length;
      if (size > limit) {
        await reader.cancel();
        return new Response(null, { status: 413 });
      }
      chunks.push(value);
    }
    const headers = new Headers({ 'Content-Type': contentType });
    for (const name of ['user-agent', 'dnt', 'sec-gpc', 'x-mdhaps-source']) {
      const value = request.headers.get(name);
      if (value && value.length <= 512) headers.set(name, value);
    }
    const response = await fetch(url, {
      method: 'POST',
      cache: 'no-store',
      redirect: 'error',
      headers,
      body: Buffer.concat(chunks),
      signal: AbortSignal.timeout(30000),
    });
    return new Response(response.body, {
      status: response.status,
      headers: { 'Content-Type': 'application/json', 'Cache-Control': 'no-store' },
    });
  } catch {
    return new Response(null, { status: 502 });
  }
}
