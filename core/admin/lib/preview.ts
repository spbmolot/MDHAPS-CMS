export function previewPublicPath(contentType: string, slug: string): string | null {
  const encodedSlug = encodeURIComponent(slug);
  if (contentType === 'post') return `/blog/${encodedSlug}`;
  if (contentType === 'page') return `/${encodedSlug}`;
  return null;
}

export function previewSiteUrl(): string {
  const configuredSiteUrl = process.env.NEXT_PUBLIC_SITE_URL?.trim();
  if (configuredSiteUrl) return configuredSiteUrl.replace(/\/+$/, '');

  // Same-origin production builds serve the public site on the admin origin;
  // standalone dev keeps using the theme server.
  const apiUrl = process.env.NEXT_PUBLIC_API_URL?.trim();
  if ((apiUrl === '' || apiUrl === '/') && typeof window !== 'undefined') {
    return window.location.origin.replace(/\/+$/, '');
  }
  return 'http://localhost:3010';
}

export function buildPreviewUrl(
  contentType: string,
  slug: string,
  token: string,
  locale = ''
): string | null {
  const path = previewPublicPath(contentType, slug);
  if (!path) return null;
  return `${previewSiteUrl()}${locale ? '/' + encodeURIComponent(locale) : ''}${path}?preview_token=${encodeURIComponent(token)}`;
}
