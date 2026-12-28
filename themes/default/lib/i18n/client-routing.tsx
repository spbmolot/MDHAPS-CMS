'use client';

import { createContext, useContext } from 'react';
import { defaultLocale, navigation, type PublicLanguages } from './config';

const Languages = createContext<PublicLanguages>({
  primary: defaultLocale,
  active: [defaultLocale],
});
export const LanguageProvider = Languages.Provider;

export function useRouting() {
  const languages = useContext(Languages);
  return { ...languages, ...navigation(languages) };
}
