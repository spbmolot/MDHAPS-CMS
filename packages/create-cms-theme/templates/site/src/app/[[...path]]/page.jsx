import { brand, project, resolvePage } from '../../lib/content';
import Site from '../../components/Site';

export const dynamic = 'force-dynamic';

/*ts:type PageProps = { params: Promise<{ path?: string[] }>; searchParams: Promise<Record<string, string | string[] | undefined>> };*/

export async function generateMetadata({ params, searchParams } /*: PageProps */) {
  const data = await resolvePage((await params).path, await searchParams);
  const { alternates, item, token } = data;
  const title = (item?.meta?.title || data.title) + ' · ' + brand;
  const description = item?.meta?.description || data.description;
  return {
    metadataBase: new URL(process.env.MDHAPS_SITE_URL || 'http://localhost:3000'),
    title,
    description,
    alternates: token ? undefined : alternates,
    openGraph: {
      title,
      description,
      siteName: brand,
      url: alternates.canonical,
      type: project === 'journal' && data.detail ? 'article' : 'website',
    },
    ...(token && { robots: { index: false, follow: false }, referrer: 'no-referrer' }),
  };
}

export default async function Page({ params, searchParams } /*: PageProps */) {
  const data = await resolvePage((await params).path, await searchParams);
  return <Site data={data} />;
}
