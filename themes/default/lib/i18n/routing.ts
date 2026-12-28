import 'server-only';
import { cache } from 'react';
import { createServerConfig } from '@mdhaps/sdk/server';
import { alternates, defaultLocale, navigation, type Locale } from './config';
import { readLanguages } from './languages';

export const getRouting = cache(async () => {
  const languages = await readLanguages(createServerConfig().apiUrl, defaultLocale, true);
  const { localizedHref } = navigation(languages);
  return {
    languages,
    localizedHref,
    metadata(locale: Locale, path: string, published?: readonly string[]) {
      return alternates(languages, locale, (code) => localizedHref(code, path), published);
    },
  };
});
