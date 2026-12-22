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

/**
 * API Route for manual cache revalidation
 *
 * POST /api/revalidate?type=tag&value=content:123
 * POST /api/revalidate?type=path&value=/blog/my-article
 *
 * Can be called from:
 * - Backend webhooks
 * - Admin panel
 * - External services
 */
export async function POST(request: NextRequest) {
  try {
    const denied = checkSecret(request);
    if (denied) return denied;

    const type = request.nextUrl.searchParams.get('type');
    const value = request.nextUrl.searchParams.get('value');

    if (!type || (type !== 'all' && !value)) {
      return NextResponse.json({ error: 'Missing type or value parameter' }, { status: 400 });
    }

    switch (type) {
      case 'tag':
        revalidateTag(value!, { expire: 0 });
        return NextResponse.json({
          revalidated: true,
          type: 'tag',
          value,
          timestamp: new Date().toISOString(),
        });

      case 'path':
        revalidatePath(value!);
        return NextResponse.json({
          revalidated: true,
          type: 'path',
          value,
          timestamp: new Date().toISOString(),
        });

      case 'all':
        // Revalidate root layout
        revalidatePath('/', 'layout');
        return NextResponse.json({
          revalidated: true,
          type: 'all',
          timestamp: new Date().toISOString(),
        });

      default:
        return NextResponse.json(
          { error: 'Invalid type. Use: tag, path, or all' },
          { status: 400 }
        );
    }
  } catch (error) {
    console.error('Revalidation error:', error);
    return NextResponse.json(
      {
        error: 'Internal server error',
        details: error instanceof Error ? error.message : 'Unknown error',
      },
      { status: 500 }
    );
  }
}

/**
 * POST with JSON body
 *
 * Body:
 * {
 *   "type": "tag",
 *   "value": "content:123",
 *   "secret": "your-secret"
 * }
 */
export async function PUT(request: NextRequest) {
  try {
    const body = await request.json();
    const { type, value, secret } = body;

    const denied = checkSecret(request, secret);
    if (denied) return denied;

    if (!type || !value) {
      return NextResponse.json({ error: 'Missing type or value in body' }, { status: 400 });
    }

    switch (type) {
      case 'tag':
        revalidateTag(value, { expire: 0 });
        break;
      case 'path':
        revalidatePath(value);
        break;
      case 'tags':
        // Multiple tags
        if (Array.isArray(value)) {
          value.forEach((tag: string) => revalidateTag(tag, { expire: 0 }));
        }
        break;
      default:
        return NextResponse.json({ error: 'Invalid type' }, { status: 400 });
    }

    return NextResponse.json({
      revalidated: true,
      type,
      value,
      timestamp: new Date().toISOString(),
    });
  } catch (error) {
    console.error('Revalidation error:', error);
    return NextResponse.json({ error: 'Internal server error' }, { status: 500 });
  }
}
