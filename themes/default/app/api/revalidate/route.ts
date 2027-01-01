import { timingSafeEqual } from 'crypto';
import { revalidateTag, revalidatePath } from 'next/cache';
import { NextRequest, NextResponse } from 'next/server';

/**
 * Reject the request unless it carries REVALIDATE_SECRET (header
 * `x-revalidate-secret`, `?secret=` or body `secret`). Without a configured
 * secret the endpoint is closed rather than open to everyone.
 */
function checkSecret(request: NextRequest, bodySecret?: unknown): NextResponse | null {
  const expected = process.env.REVALIDATE_SECRET;
  if (!expected) {
    return NextResponse.json({ error: 'REVALIDATE_SECRET is not configured' }, { status: 503 });
  }

  const given =
    request.headers.get('x-revalidate-secret') ??
    request.nextUrl.searchParams.get('secret') ??
    (typeof bodySecret === 'string' ? bodySecret : '');
  const a = Buffer.from(given);
  const b = Buffer.from(expected);
  if (a.length !== b.length || !timingSafeEqual(a, b)) {
    return NextResponse.json({ error: 'Invalid secret' }, { status: 401 });
  }
  return null;
}

// Next counts tag and path limits in UTF-16 code units.
const maxTagLength = 256;
const maxTags = 128;
const maxPathLength = 1024;

function validText(value: unknown): value is string {
  return (
    typeof value === 'string' &&
    value.length > 0 &&
    value === value.trim() &&
    !/[\p{Cc}\p{Cs}]/u.test(value)
  );
}

function validTag(value: unknown): value is string {
  return validText(value) && value.length <= maxTagLength && !value.includes(',');
}

function validPath(value: unknown): value is string {
  return (
    validText(value) &&
    value.length <= maxPathLength &&
    value.startsWith('/') &&
    !value.startsWith('//') &&
    !/[\\?#[\]]/.test(value) &&
    !value.split('/').some((part) => part === '..' || part === '.')
  );
}

function batchTags(value: unknown): string[] | null {
  if (!Array.isArray(value) || !value.length || value.length > maxTags) return null;
  const tags = value.filter(validTag);
  if (tags.length === value.length) return tags;

  // A 1.x API may include an overlong content-{type}-{slug} identifier.
  // Next cannot store that tag. Both real parent tags must cover its entry.
  if (!tags.includes('content')) return null;
  const parents = tags.filter((tag) => /^content-[a-z0-9_-]{1,100}$/.test(tag));
  for (const tag of value) {
    if (validTag(tag)) continue;
    if (
      !validText(tag) ||
      tag.length <= maxTagLength ||
      tag.length > 364 ||
      !parents.some(
        (parent) =>
          tag.startsWith(parent + '-') &&
          /^[a-z0-9][a-z0-9-]{0,254}$/.test(tag.slice(parent.length + 1))
      )
    ) {
      return null;
    }
  }
  return tags;
}

function invalid() {
  return NextResponse.json({ error: 'Invalid revalidation request' }, { status: 400 });
}

function internalError() {
  // The exception can contain a full URL, a token or part of the request body.
  console.error('Cache revalidation failed');
  return NextResponse.json({ error: 'Internal server error' }, { status: 500 });
}

function revalidate(type: unknown, value: unknown, method: 'POST' | 'PUT') {
  if (type === 'tag' && validTag(value)) {
    revalidateTag(value, { expire: 0 });
  } else if (type === 'path' && validPath(value)) {
    revalidatePath(value);
  } else if (method === 'POST' && type === 'all') {
    revalidatePath('/', 'layout');
    return NextResponse.json({ revalidated: true, type, timestamp: new Date().toISOString() });
  } else if (method === 'PUT' && type === 'tags') {
    const tags = batchTags(value);
    if (!tags) return invalid();
    for (const tag of tags) revalidateTag(tag, { expire: 0 });
  } else {
    return invalid();
  }
  return NextResponse.json({ revalidated: true, type, value, timestamp: new Date().toISOString() });
}

// Legacy clients use POST query parameters for a tag, a path or the entire site.
export async function POST(request: NextRequest) {
  try {
    const denied = checkSecret(request);
    if (denied) return denied;
    const params = request.nextUrl.searchParams;
    return revalidate(params.get('type'), params.get('value'), 'POST');
  } catch {
    return internalError();
  }
}

// PUT accepts a JSON object. Only clients without header/query credentials
// can authenticate with a body secret.
export async function PUT(request: NextRequest) {
  try {
    const external =
      request.headers.has('x-revalidate-secret') || request.nextUrl.searchParams.has('secret');
    if (external || !process.env.REVALIDATE_SECRET) {
      const denied = checkSecret(request);
      if (denied) return denied;
    }
    let body: unknown;
    try {
      body = await request.json();
    } catch (error) {
      if (
        request.signal.aborted ||
        error instanceof SyntaxError ||
        (error instanceof Error &&
          (error.name === 'AbortError' ||
            error.message === 'aborted' ||
            ('code' in error && error.code === 'ECONNRESET')))
      ) {
        return invalid();
      }
      throw error;
    }
    if (request.signal.aborted || !body || typeof body !== 'object' || Array.isArray(body)) {
      return invalid();
    }
    const { type, value, secret } = body as Record<string, unknown>;
    if (!external) {
      const denied = checkSecret(request, secret);
      if (denied) return denied;
    }
    return revalidate(type, value, 'PUT');
  } catch {
    return internalError();
  }
}
