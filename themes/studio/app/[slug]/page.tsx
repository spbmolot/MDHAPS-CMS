import { Catalog } from '../catalog';
import { isLocale } from '../i18n';
import { pageMetadata } from '../metadata';
export async function generateMetadata({
  params,
  searchParams,
}: {
  params: Promise<{ slug: string }>;
  searchParams: Promise<{ preview_token?: string }>;
}) {
  const { slug } = await params;
  const { preview_token } = await searchParams;
  return isLocale(slug)
    ? pageMetadata('page', 'home', slug, preview_token)
    : pageMetadata('page', slug, undefined, preview_token);
}

export default async function Page({
  params: route,
  searchParams: queryParams,
}: {
  params: Promise<{ slug: string }>;
  searchParams: Promise<{ preview_token?: string }>;
}) {
  const params = await route;
  const searchParams = await queryParams;
  if (isLocale(params.slug)) {
    return <Catalog slug="home" locale={params.slug} token={searchParams.preview_token} />;
  }
  return <Catalog slug={params.slug} token={searchParams.preview_token} />;
}
