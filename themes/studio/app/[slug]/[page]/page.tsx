import { notFound } from 'next/navigation';

import { Catalog } from '../../catalog';
import { isLocale } from '../../i18n';
import { pageMetadata } from '../../metadata';
export async function generateMetadata({
  params,
  searchParams,
}: {
  params: Promise<{ slug: string; page: string }>;
  searchParams: Promise<{ preview_token?: string }>;
}) {
  const { slug, page } = await params;
  const { preview_token } = await searchParams;
  return isLocale(slug) ? pageMetadata('page', page, slug, preview_token) : {};
}

export default async function LocalizedPage({
  params: route,
  searchParams: queryParams,
}: {
  params: Promise<{ slug: string; page: string }>;
  searchParams: Promise<{ preview_token?: string }>;
}) {
  const params = await route;
  const searchParams = await queryParams;
  if (!isLocale(params.slug)) notFound();
  return <Catalog slug={params.page} locale={params.slug} token={searchParams.preview_token} />;
}
