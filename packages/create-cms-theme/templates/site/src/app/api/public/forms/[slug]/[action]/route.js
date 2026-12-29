import { apiBase, formSlug } from '../../../../../../lib/content';

// Standalone deployments expose exactly two anonymous actions for this form.
// CMS credentials, cookies, redirects and arbitrary headers never cross this boundary.
export async function POST(request, { params }) {
  const { slug, action } = await params;
  const root = apiBase();
  if (!root || slug !== formSlug || !['view', 'submit'].includes(action)) {
    return new Response(null, { status: 404 });
  }
  const media = request.headers.get('content-type') ?? '';
  if (
    media.split(';')[0].trim().toLowerCase() !==
    (action === 'view' ? 'application/json' : 'multipart/form-data')
  ) {
    return new Response(null, { status: 415 });
  }
  if (!request.body) return new Response(null, { status: 400 });
  const max = action === 'view' ? 2048 : 128 * 1024;
  const chunks = [];
  let length = 0;
  for await (const part of request.body) {
    length += part.length;
    if (length > max) return new Response(null, { status: 413 });
    chunks.push(part);
  }
  try {
    const response = await fetch(
      root + '/public/forms/' + encodeURIComponent(slug) + '/' + action,
      {
        method: 'POST',
        headers: { 'Content-Type': media },
        body: Buffer.concat(chunks),
        signal: AbortSignal.timeout(15000),
        cache: 'no-store',
        credentials: 'omit',
        redirect: 'error',
      }
    );
    return new Response(response.body, {
      status: response.status,
      headers: { 'Content-Type': 'application/json', 'Cache-Control': 'private, no-store' },
    });
  } catch {
    return new Response(null, { status: 502 });
  }
}
