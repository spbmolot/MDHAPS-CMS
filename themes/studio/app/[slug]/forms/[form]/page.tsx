import type { Prefill } from '@mdhaps/forms/schema';

import { FormPage } from '../../../FormPage';

export default async function Page({
  params,
  searchParams,
}: {
  params: Promise<{ slug: string; form: string }>;
  searchParams: Promise<Prefill>;
}) {
  const { slug, form } = await params;
  return <FormPage language={slug} slug={form} query={await searchParams} />;
}
