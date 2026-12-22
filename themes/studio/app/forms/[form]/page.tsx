import type { Prefill } from '@mdhaps/forms/schema';

import { FormPage } from '../../FormPage';

export default async function Page({
  params,
  searchParams,
}: {
  params: Promise<{ form: string }>;
  searchParams: Promise<Prefill>;
}) {
  const { form } = await params;
  return <FormPage slug={form} query={await searchParams} />;
}
