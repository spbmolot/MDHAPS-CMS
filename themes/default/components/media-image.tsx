import type { ImageMetadata } from '@mdhaps/sdk';
import { imageSrcSet } from '@/lib/media';

interface MediaImageProps {
  src: string;
  alt: string;
  sizes: string;
  metadata?: ImageMetadata;
  width?: number;
  height?: number;
  priority?: boolean;
  className?: string;
}

/** A native picture element keeps the original file as a format fallback. */
export function MediaImage({
  src,
  alt,
  sizes,
  metadata,
  width,
  height,
  priority,
  className,
}: MediaImageProps) {
  const srcSet = imageSrcSet(metadata);
  const point = metadata?.focal_point;
  return (
    <picture className="block min-w-0">
      {srcSet && <source type="image/webp" srcSet={srcSet} sizes={sizes} />}
      <img
        src={src}
        alt={alt}
        width={metadata?.width ?? width}
        height={metadata?.height ?? height}
        loading={priority ? 'eager' : 'lazy'}
        decoding="async"
        className={className}
        style={point ? { objectPosition: `${point.x * 100}% ${point.y * 100}%` } : undefined}
      />
    </picture>
  );
}
