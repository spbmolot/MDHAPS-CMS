'use client';

import { useEffect, useState } from 'react';
import { BrandMark } from '@/components/BrandMark';
import { apiFetch } from '@/lib/api';
import { mediaUrl } from '@/lib/media';
import type { Brand } from './types';

export const brandChanged = 'mdhaps:fleet-brand';

// The mark sits on the agency's own color, independently of the dashboard theme.
function markColor(hex: string) {
  const [r, g, b] = [1, 3, 5].map((i) => {
    const channel = parseInt(hex.slice(i, i + 2), 16) / 255;
    return channel <= 0.04045 ? channel / 12.92 : ((channel + 0.055) / 1.055) ** 2.4;
  });
  return 0.2126 * r + 0.7152 * g + 0.0722 * b > 0.179 ? '#000' : '#fff';
}

export function AgencyMark({
  brand,
  compact = false,
}: {
  brand?: Brand | null;
  compact?: boolean;
}) {
  const size = compact ? 'size-7 sm:size-9' : 'size-9';
  const image = brand?.logo_url;
  if (!brand)
    return (
      <>
        <BrandMark className={size} /> MDHAPS
      </>
    );
  const letter = Array.from(brand.name.trim().toUpperCase())[0] || 'M';
  const ink = markColor(brand.color);
  return (
    <>
      {image?.startsWith('/uploads/') ? (
        // eslint-disable-next-line @next/next/no-img-element
        <img
          className={size + ' shrink-0 rounded-lg object-contain'}
          src={mediaUrl(image)}
          alt=""
        />
      ) : (
        <svg className={size + ' shrink-0'} viewBox="0 0 40 40" aria-hidden>
          <rect width="40" height="40" rx="12" fill={brand.color} />
          {letter === 'M' || letter === 'М' ? (
            <path
              d="M9 28V12l11 9 11-9v16"
              stroke={ink}
              strokeWidth="4"
              fill="none"
              strokeLinejoin="round"
            />
          ) : (
            <text
              x="20"
              y="21"
              fontSize="23"
              fontWeight="700"
              textAnchor="middle"
              dominantBaseline="central"
              fill={ink}
            >
              {letter}
            </text>
          )}
        </svg>
      )}
      <span className="truncate text-[1.04rem] leading-tight tracking-tight" title={brand.name}>
        {brand.name}
      </span>
    </>
  );
}

export function LoginIdentity() {
  const [brand, setBrand] = useState<Brand | null>(null);
  useEffect(() => {
    const controller = new AbortController();
    void apiFetch('/api/fleet/brand', { signal: controller.signal })
      .then(async (response) => {
        if (response.ok) {
          const data: Brand | null = await response.json();
          if (!controller.signal.aborted) setBrand(data);
        }
      })
      .catch(() => {
        /* The default identity works even while offline. */
      });
    return () => controller.abort();
  }, []);
  return <AgencyMark compact brand={brand} />;
}
