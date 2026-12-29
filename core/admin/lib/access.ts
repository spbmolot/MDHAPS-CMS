'use client';

import { createContext, useContext } from 'react';
import { en, type Dictionary } from './i18n/en';
import type { TFunction } from './i18n';
import type { Membership } from '@/components/fleet/types';

export type Permission = keyof Dictionary['permissions'];

export interface Account {
  id: string;
  email: string;
  username: string;
  first_name: string | null;
  last_name: string | null;
  created_at: string;
  role: string;
  fleet?: Membership | null;
  permissions: string[];
}

export function permissionLabel(key: string, t: TFunction) {
  return Object.hasOwn(en.permissions, key) ? t(`permissions.${key as Permission}`) : key;
}

// Only display actions the server grants. Ownership and publication are
// checked against the saved entry, never against unsaved form data.
export function accessFor(account: Account) {
  const can = (permission: Permission) => account.permissions.includes(permission);
  const canCreate = can('content:write') || can('content:write:own');
  const canUpload = can('media:write') || can('media:write:own');
  const canEditMedia = (item: { uploaded_by: string | null }) =>
    can('media:write') || (can('media:write:own') && item.uploaded_by === account.id);
  const canEdit = (item: {
    created_by: string;
    status: string;
    publish_at: string | null;
    unpublish_at: string | null;
  }) =>
    item.status === 'published' || item.publish_at || item.unpublish_at
      ? can('content:publish')
      : can('content:write') || (can('content:write:own') && item.created_by === account.id);

  // Check the most specific route first. The settings index is also a
  // directory of links for people with just one delegated capability.
  const settings: Record<string, Permission> = {
    '/settings/api-keys': 'api_keys:manage',
    '/settings/audit-log': 'audit:read',
    '/settings/content-types': 'content_types:manage',
    '/settings/locales': 'locales:manage',
    '/settings/webhooks': 'webhooks:manage',
  };
  const routes: Record<string, boolean> = {
    '/sites': !!account.fleet,
    ...Object.fromEntries(
      Object.entries(settings).map(([path, permission]) => [path, can(permission)])
    ),
    '/settings':
      can('settings:manage') || can('operations:read') || Object.values(settings).some(can),
    '/content/new': canCreate,
    '/calendar': can('content:read'),
    '/launch': ['super_admin', 'admin'].includes(account.role) && can('settings:manage'),
    '/audit': can('content:read') && can('translations:read') && can('versions:read'),
    '/dependencies': can('content:read') && can('translations:read') && can('versions:read'),
    '/transfer': can('content:write'),
    '/sandbox': can('content:write'),
    '/content': can('content:read') || can('versions:read') || can('translations:read'),
    '/translations': can('content:read') && can('translations:read') && can('versions:read'),
    '/comments': can('comments:moderate'),
    '/forms': can('forms:manage') || can('leads:manage'),
    '/media': can('media:read'),
    '/analytics': can('analytics:read'),
    '/appearance': can('themes:manage'),
    '/plugins': can('plugins:manage'),
    '/users': can('users:manage') || can('roles:manage'),
    '/dashboard': account.role !== 'fleet_client',
    '/profile': true,
  };
  const canVisit = (path: string) => {
    const route = Object.keys(routes).find((href) => path === href || path.startsWith(href + '/'));
    if (account.role === 'fleet_client' && route !== '/profile' && route !== '/sites') return false;
    return !!route && routes[route];
  };
  return { account, can, canVisit, canCreate, canUpload, canEdit, canEditMedia };
}

export const AccessContext = createContext<ReturnType<typeof accessFor> | null>(null);

export function useAccess() {
  const access = useContext(AccessContext);
  if (!access) throw new Error('Expected account from dashboard layout');
  return access;
}
