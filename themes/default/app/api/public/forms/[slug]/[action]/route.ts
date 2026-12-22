import { postForm } from '@mdhaps/forms/server';

export async function POST(
  request: Request,
  context: { params: Promise<{ slug: string; action: string }> }
) {
  return postForm(request, await context.params);
}
