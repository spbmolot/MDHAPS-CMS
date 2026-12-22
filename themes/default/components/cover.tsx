import type { ImageMetadata } from '@mdhaps/sdk';
import { Illustration } from './illustration';
import { MediaImage } from './media-image';

// The same article gets the same illustration across locales, pagination and previews.
// Explicit media always takes precedence over the theme's decorative artwork.
const prints = [
  { art: 'camera', subject: /camera|photograph|studio-kit|shoot|makeup|lens/i },
  { art: 'frame', subject: /photo|image|thumbnail|cover|media|gallery|backdrop|delivery/i },
  { art: 'key', subject: /author|access|key|permission|lock|secur|pass/i },
  {
    art: 'letters',
    subject: /translat|locale|language|typograph|letter|font|version|restore/i,
  },
  {
    art: 'conversation',
    subject: /comment|discussion|interview|conversation|editor|approval/i,
  },
  { art: 'calendar', subject: /schedule|date|launch|booking|cancel|agenda|plan/i },
  { art: 'dashboard', subject: /analytics|data|traffic|chart|statistic|report|rates|pricing/i },
] as const;

function illustration(slug: string) {
  const matched = prints.find(({ subject }) => subject.test(slug));
  if (matched) return matched.art;
  let index = 0;
  for (const letter of slug) index = (index * 31 + letter.charCodeAt(0)) % prints.length;
  return prints[index].art;
}

interface CoverProps {
  slug: string;
  title: string;
  src?: string;
  metadata?: ImageMetadata;
  large?: boolean;
}

export function Cover({ slug, title, src, metadata, large }: CoverProps) {
  const treatment = 'transition-transform duration-500 group-hover:scale-[1.03]';
  return (
    <div className="overflow-hidden rounded-2xl">
      {src ? (
        <MediaImage
          src={src}
          metadata={metadata}
          sizes={
            large
              ? '(min-width: 1024px) 600px, 100vw'
              : '(min-width: 1024px) 380px, (min-width: 640px) 50vw, 100vw'
          }
          priority={large}
          alt={title}
          className={`aspect-[27/16] w-full object-cover ${treatment}`}
        />
      ) : (
        <Illustration name={illustration(slug)} className={`artwork ${treatment}`} />
      )}
    </div>
  );
}
