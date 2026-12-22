import type { FocalPoint, Media } from '@mdhaps/sdk';
import { API_URL } from '@/lib/api';

export function mediaUrl(url: string) {
  return url.startsWith('/') ? `${API_URL}${url}` : url;
}

export function thumbnail(item: Pick<Media, 'url' | 'variants'>) {
  return mediaUrl(item.variants?.[0]?.url ?? item.url);
}

export function objectPosition(point?: FocalPoint | null) {
  return point ? `${point.x * 100}% ${point.y * 100}%` : 'center';
}
