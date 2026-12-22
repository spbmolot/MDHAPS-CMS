'use client';

import { useContext, useSyncExternalStore } from 'react';
import {
  accentStore,
  connectAccentProfile,
  notifyAccentChange,
  setProfileLocale,
  setProfileTheme,
} from '../../../packages/appearance/profile';
import { AccessContext } from './access';
import { apiFetch } from './api';

export { notifyAccentChange, setProfileLocale, setProfileTheme };

export const connectProfile = () => connectAccentProfile(apiFetch);

export function useAccentProfile() {
  const state = useSyncExternalStore(
    accentStore.subscribe,
    accentStore.getSnapshot,
    accentStore.getServerSnapshot
  );
  return { ...state, retry: accentStore.retry };
}

// Login stays local. In the dashboard, never write a user's choice to guest
// storage while the first appearance request is pending or unavailable.
export function usePreferencesReady() {
  const account = useContext(AccessContext);
  const { profile } = useAccentProfile();
  return !account || profile;
}
