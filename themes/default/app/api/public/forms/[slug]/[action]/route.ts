import { getOptions, postForm } from '@mdhaps/forms/server';

export async function POST(
  request: Request,
  context: { params: Promise<{ slug: string; action: string }> }
) {
  return postForm(request, await context.params);
}

export async function GET(
  request: Request,
  context: { params: Promise<{ slug: string; action: string }> }
) {
  return getOptions(request, await context.params);
}
