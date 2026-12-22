import type { Metadata } from 'next';
import Link from 'next/link';
import { ArrowRight, ArrowUpRight } from 'lucide-react';
import { getContent, createServerConfig } from '@mdhaps/sdk/server';
import { Illustration } from '@/components/illustration';
import { PostCard } from '@/components/post-card';
import { getImageMetadata } from '@/lib/media';
import { getDictionary } from '@/lib/i18n/get-dictionary';
import { localeAlternates, localizedHref } from '@/lib/i18n/config';
import { localeOrDefault, requireLocale } from '@/lib/i18n/require-locale';

import { adminUrl } from '@/lib/admin-url';

interface PageProps {
  params: Promise<{ locale: string }>;
}

export async function generateMetadata({ params: route }: PageProps): Promise<Metadata> {
  const params = await route;
  const locale = localeOrDefault(params.locale);
  return {
    alternates: {
      canonical: localizedHref(locale, '/'),
      languages: localeAlternates('/'),
    },
  };
}

export default async function HomePage({ params: route }: PageProps) {
  const params = await route;
  const locale = requireLocale(params.locale);
  const dict = await getDictionary(locale);
  const config = createServerConfig({ revalidate: 60 });

  const cardLabels = {
    anonymous: dict.postCard.anonymous,
    noExcerpt: dict.postCard.noExcerpt,
    draft: dict.postCard.draft,
    minRead: dict.post.minRead,
  };

  // Fetch latest posts
  let posts: any[] = [];
  let totalPosts = 0;
  try {
    const response = await getContent('post', { locale, config, limit: 3, status: 'published' });
    posts = response.items;
    totalPosts = response.total || 0;
  } catch (e) {
    // API may not be running yet
  }

  const images = await getImageMetadata(posts.map((p) => p.fields?.featured_image));
  return (
    <div className="shell">
      <section className="grid items-center gap-6 border-b border-border py-10 sm:py-14 md:grid-cols-2 md:gap-4 lg:py-16">
        <div className="min-w-0">
          <p className="eyebrow">{dict.home.badge}</p>
          <h1 className="mt-5 text-balance text-[clamp(2.65rem,6vw,5rem)] font-bold leading-[1.02] tracking-[-0.065em]">
            {dict.home.titlePrefix}
            <span className="text-primary">{dict.home.titleBrand}</span>
            {dict.home.titleSuffix}
          </h1>
          <p className="mt-5 max-w-[28rem] text-pretty leading-relaxed text-muted lg:text-lg">
            {dict.home.tagline}
          </p>
          <div className="mt-7 flex flex-wrap items-center gap-x-6 gap-y-3">
            <Link href={localizedHref(locale, '/blog')} className="button">
              {dict.home.viewBlog}
              <ArrowRight className="size-4 rtl:rotate-180" aria-hidden="true" />
            </Link>
            <a
              href={adminUrl}
              className="inline-flex min-h-11 items-center gap-1.5 text-sm font-semibold hover:text-primary"
            >
              {dict.home.adminPanel}
              <ArrowUpRight className="size-4 rtl:-rotate-90" aria-hidden="true" />
            </a>
          </div>
        </div>
        <Illustration name="workshop" className="workshop mx-auto max-w-sm md:max-w-none" />
      </section>
      {posts.length > 0 && (
        <section className="py-10 sm:py-12">
          <div className="mb-7 flex flex-wrap items-center justify-between gap-4">
            <h2 className="section-title">{dict.home.latestPosts}</h2>
            {totalPosts > posts.length && (
              <Link href={localizedHref(locale, '/blog')} className="text-link">
                {dict.home.viewAllPosts}
                <ArrowRight className="size-4 rtl:rotate-180" aria-hidden="true" />
              </Link>
            )}
          </div>
          <div className="grid gap-x-6 gap-y-9 sm:grid-cols-2 lg:grid-cols-3 lg:gap-x-8">
            {posts.map((post) => (
              <PostCard
                key={post.id}
                post={post}
                image={images[post.fields?.featured_image]}
                locale={locale}
                labels={cardLabels}
              />
            ))}
          </div>
        </section>
      )}
      <section className="mt-5 rounded-3xl bg-surface-muted px-6 py-8 sm:p-10">
        <h2 className="section-title">{dict.home.featuresTitle}</h2>
        <ol className="mt-8 grid gap-8 md:grid-cols-3">
          {dict.home.features.map((feature, index) => (
            <li key={feature.title}>
              <h3 className="flex gap-3 text-lg font-semibold tracking-tight">
                <span aria-hidden="true" className="font-mono text-primary">
                  0{index + 1}
                </span>
                {feature.title}
              </h3>
              <p className="mt-2 max-w-md text-[15px] leading-relaxed text-muted">{feature.text}</p>
            </li>
          ))}
        </ol>
      </section>
    </div>
  );
}
