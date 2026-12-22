import { Catalog } from '../catalog';
import { isLocale } from '../i18n';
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
