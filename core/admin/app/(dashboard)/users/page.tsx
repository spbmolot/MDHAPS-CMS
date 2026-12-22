'use client';

import { useEffect, useState } from 'react';
import { Pencil, Trash2, UserPlus } from 'lucide-react';
import RoleEditor, { type Role, type RoleDirectory } from '@/components/RoleEditor';
import { useAccess, permissionLabel } from '@/lib/access';
import { parseApiErrorResponse } from '@/lib/apiError';
import { apiFetch } from '@/lib/api';
import { useI18n } from '@/lib/i18n';
import {
  alertError,
  badgeMuted,
  badgePrimary,
  badgeSuccess,
  btnPrimary,
  btnSecondary,
  cardClass,
  inputClass,
  overlayClass,
  pageDescriptionClass,
  pageTitleClass,
  spinnerClass,
} from '@/components/ui';

interface User {
  id: string;
  name: string;
  email: string;
  username: string;
  role: string;
  role_id: string;
  is_active: boolean;
  last_login: string | null;
  created_at: string | null;
}

export default function UsersPage() {
  const { t, locale } = useI18n();
  const { can, account } = useAccess();
  const manageUsers = can('users:manage');
  const manageRoles = can('roles:manage');
  const [error, setError] = useState('');
  const [editing, setEditing] = useState<Role | null | undefined>();
  const [activeTab, setActiveTab] = useState<'users' | 'roles'>(manageUsers ? 'users' : 'roles');
  const [users, setUsers] = useState<User[]>([]);
  const [directory, setDirectory] = useState<RoleDirectory>();
  const roles = directory?.items ?? [];
  const tab = !manageUsers ? 'roles' : activeTab;
  const canManageUser = (user: User) =>
    user.id !== account.id && roles.some((role) => role.id === user.role_id && role.manageable);
  const [loading, setLoading] = useState(true);
  const [showInviteModal, setShowInviteModal] = useState(false);
  const [inviteForm, setInviteForm] = useState({
    email: '',
    username: '',
    password: '',
    first_name: '',
    last_name: '',
    role_id: '',
  });

  async function fetchUsers() {
    if (!manageUsers) return;
    try {
      const items: User[] = [];
      for (let page = 1; ; page++) {
        const res = await apiFetch(`/api/admin/users?limit=100&page=${page}`);
        if (!res.ok) throw new Error();
        const data = await res.json();
        items.push(...data.items);
        if (page >= data.pages || !data.items.length) break;
      }
      setUsers(items);
    } catch {
      setError(t('access.loadFailed'));
    }
  }

  async function fetchRoles() {
    try {
      const res = await apiFetch('/api/admin/roles');
      if (!res.ok) throw new Error();
      setDirectory(await res.json());
    } catch {
      setError(t('access.loadFailed'));
    }
  }

  useEffect(() => {
    setLoading(true);
    void Promise.all([fetchUsers(), fetchRoles()]).finally(() => setLoading(false));
  }, [manageUsers, manageRoles]);

  async function removeRole(role: Role) {
    if (!confirm(t('access.confirmDelete', { name: role.name }))) return;
    setError('');
    try {
      const res = await apiFetch(`/api/admin/roles/${role.id}`, { method: 'DELETE' });
      if (res.ok) await fetchRoles();
      else setError((await parseApiErrorResponse(res, t('access.failed'))).message);
    } catch {
      setError(t('access.failed'));
    }
  }

  const handleDeleteUser = async (userId: string) => {
    if (!confirm(t('users.confirmDeleteUser'))) return;
    try {
      const res = await apiFetch(`/api/admin/users/${userId}`, {
        method: 'DELETE',
      });
      if (res.ok) {
        setError('');
        await fetchUsers();
      } else {
        setError((await parseApiErrorResponse(res, t('access.failed'))).message);
      }
    } catch {
      setError(t('access.failed'));
    }
  };

  const handleChangeUserRole = async (userId: string, newRoleId: string) => {
    try {
      const res = await apiFetch(`/api/admin/users/${userId}`, {
        method: 'PATCH',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({ role_id: newRoleId }),
      });
      if (res.ok) {
        setError('');
        await fetchUsers();
      } else {
        setError((await parseApiErrorResponse(res, t('access.failed'))).message);
      }
    } catch {
      setError(t('access.failed'));
    }
  };

  const handleCreateUser = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      const res = await apiFetch(`/api/admin/users`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify(inviteForm),
      });
      if (res.ok) {
        setShowInviteModal(false);
        setInviteForm({
          email: '',
          username: '',
          password: '',
          first_name: '',
          last_name: '',
          role_id: '',
        });
        fetchUsers();
      } else {
        alert((await parseApiErrorResponse(res, t('users.createFailed'))).message);
      }
    } catch {
      alert(t('users.createFailed'));
    }
  };

  const activeUsers = users.filter((u) => u.is_active).length;

  if (loading) {
    return (
      <div className="flex items-center justify-center h-64">
        <div className={spinnerClass}></div>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-col items-stretch gap-4 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className={pageTitleClass}>{t('users.title')}</h1>
          <p className={pageDescriptionClass}>{t('users.subtitle')}</p>
        </div>
        {manageUsers && tab === 'users' && (
          <button onClick={() => setShowInviteModal(true)} className={btnPrimary}>
            <UserPlus className="w-4 h-4" />
            {t('users.inviteUser')}
          </button>
        )}
      </div>

      {error && (
        <div role="alert" className={alertError}>
          {error}
        </div>
      )}

      {manageUsers && (
        <>
          {/* Stats */}
          <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
            <div className={`${cardClass} p-4`}>
              <div className="text-2xl font-bold text-foreground">{users.length}</div>
              <div className="text-sm text-muted">{t('users.totalUsers')}</div>
            </div>
            <div className={`${cardClass} p-4`}>
              <div className="text-2xl font-bold text-success">{activeUsers}</div>
              <div className="text-sm text-muted">{t('common.active')}</div>
            </div>
            <div className={`${cardClass} p-4`}>
              <div className="text-2xl font-bold text-warning">{users.length - activeUsers}</div>
              <div className="text-sm text-muted">{t('common.inactive')}</div>
            </div>
            <div className={`${cardClass} p-4`}>
              <div className="text-2xl font-bold text-foreground">{roles.length}</div>
              <div className="text-sm text-muted">{t('users.roles')}</div>
            </div>
          </div>

          {/* Tabs */}
          <div className="flex gap-1 border-b border-border">
            <button
              onClick={() => setActiveTab('users')}
              className={`px-2 sm:px-4 py-2 text-sm font-medium transition-colors border-b-2 -mb-px ${
                tab === 'users'
                  ? 'text-primary border-primary'
                  : 'text-muted border-transparent hover:text-foreground'
              }`}
            >
              {t('users.tabUsers')}
            </button>
            <button
              onClick={() => setActiveTab('roles')}
              className={`px-2 sm:px-4 py-2 text-sm font-medium transition-colors border-b-2 -mb-px ${
                tab === 'roles'
                  ? 'text-primary border-primary'
                  : 'text-muted border-transparent hover:text-foreground'
              }`}
            >
              {t('users.tabRoles')}
            </button>
          </div>
        </>
      )}
      {/* Users Tab */}
      {tab === 'users' && (
        <div className="space-y-3">
          {users.map((user) => (
            <div
              key={user.id}
              className={`${cardClass} p-6 hover:border-border-strong transition-colors`}
            >
              <div className="flex items-center justify-between flex-wrap gap-4">
                <div className="flex min-w-0 max-w-full items-center gap-4 [&>div]:min-w-0 [&>div]:[overflow-wrap:anywhere]">
                  {/* Avatar — the one place the brand gradient shows per user */}
                  <div className="w-12 h-12 shrink-0 rounded-full bg-brand-gradient flex items-center justify-center text-primary-foreground font-semibold shadow-sm">
                    {user.name.charAt(0)}
                  </div>

                  {/* User Info */}
                  <div>
                    <div className="flex items-center gap-2">
                      <h3 className="font-semibold text-foreground">{user.name}</h3>
                      <span className={user.is_active ? badgeSuccess : badgeMuted}>
                        {user.is_active ? t('common.active') : t('common.inactive')}
                      </span>
                    </div>
                    <div className="text-sm text-muted mt-1">{user.email}</div>
                    {user.last_login && (
                      <div className="text-xs text-muted/70 mt-1">
                        {t('users.lastLogin', {
                          date: new Date(user.last_login).toLocaleDateString(locale),
                        })}
                      </div>
                    )}
                  </div>
                </div>

                <div className="flex items-center gap-3">
                  {/* Role Select */}
                  <select
                    disabled={!canManageUser(user)}
                    value={user.role_id}
                    onChange={(e) => handleChangeUserRole(user.id, e.target.value)}
                    aria-label={t('users.roleAria')}
                    className="px-3 py-1.5 bg-background border border-border rounded-lg text-foreground text-sm focus:outline-none focus:border-primary focus:ring-2 focus:ring-ring transition-colors"
                  >
                    {roles.map((role) => (
                      <option key={role.id} value={role.id} disabled={!role.manageable}>
                        {role.name}
                      </option>
                    ))}
                  </select>

                  {canManageUser(user) && (
                    <button
                      onClick={() => handleDeleteUser(user.id)}
                      aria-label={t('users.deleteUserAria')}
                      className="p-2 rounded-lg text-muted hover:text-danger hover:bg-danger/10 transition-colors"
                    >
                      <Trash2 className="w-5 h-5" />
                    </button>
                  )}
                </div>
              </div>
            </div>
          ))}
        </div>
      )}

      {/* Roles Tab */}
      {tab === 'roles' && (
        <div className="space-y-4">
          {manageRoles && directory && (
            <div className="flex justify-end">
              <button onClick={() => setEditing(null)} className={`${btnPrimary} text-sm`}>
                {t('users.createCustomRole')}
              </button>
            </div>
          )}

          <div className="grid gap-4">
            {roles.map((role) => (
              <div key={role.id} data-testid={`role-${role.name}`} className={`${cardClass} p-6`}>
                <div className="flex items-start justify-between mb-4">
                  <div>
                    <div className="flex items-center gap-2">
                      <h3 className="text-lg font-semibold text-foreground">{role.name}</h3>
                      {role.system && <span className={badgeMuted}>{t('users.systemRole')}</span>}
                    </div>
                    <p className="text-foreground/80 mt-1">{role.description}</p>
                    {manageUsers && (
                      <div className="text-sm text-muted mt-2">
                        {t('users.usersCount', {
                          count: users.filter((u) => u.role_id === role.id).length,
                        })}
                      </div>
                    )}
                  </div>

                  {manageRoles && role.manageable && !role.system && role.name !== account.role && (
                    <div className="flex gap-2">
                      <button
                        onClick={() => {
                          setError('');
                          setEditing(role);
                        }}
                        aria-label={t('users.editRoleAria')}
                        className="p-2 rounded-lg text-muted hover:text-foreground hover:bg-foreground/5 transition-colors"
                      >
                        <Pencil className="w-5 h-5" />
                      </button>
                      <button
                        onClick={() => removeRole(role)}
                        aria-label={t('users.deleteRoleAria')}
                        className="p-2 rounded-lg text-muted hover:text-danger hover:bg-danger/10 transition-colors"
                      >
                        <Trash2 className="w-5 h-5" />
                      </button>
                    </div>
                  )}
                </div>

                {/* Permissions */}
                <div>
                  <div className="text-sm font-medium text-foreground mb-2">
                    {t('users.permissions')}
                  </div>
                  <div className="flex flex-wrap gap-2">
                    {role.permissions.map((permission) => (
                      <span key={permission} title={permission} className={badgePrimary}>
                        {permissionLabel(permission, t)}
                      </span>
                    ))}
                  </div>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {manageRoles && editing !== undefined && directory && (
        <RoleEditor
          role={editing}
          directory={directory}
          onClose={() => setEditing(undefined)}
          onSaved={() => {
            setEditing(undefined);
            setError('');
            void fetchRoles();
          }}
        />
      )}

      {/* Invite User Modal */}
      {manageUsers && showInviteModal && (
        <div className={overlayClass}>
          <div
            className={`${cardClass} shadow-pop p-6 w-full max-w-md max-h-[90vh] overflow-y-auto`}
          >
            <h2 className="text-xl font-bold text-foreground mb-4">{t('users.createUser')}</h2>
            <form onSubmit={handleCreateUser} className="space-y-4">
              <div>
                <label className="block text-sm text-foreground/80 mb-1">{t('users.email')}</label>
                <input
                  type="email"
                  required
                  value={inviteForm.email}
                  onChange={(e) => setInviteForm({ ...inviteForm, email: e.target.value })}
                  className={inputClass}
                />
              </div>
              <div>
                <label className="block text-sm text-foreground/80 mb-1">
                  {t('users.username')}
                </label>
                <input
                  type="text"
                  required
                  value={inviteForm.username}
                  onChange={(e) => setInviteForm({ ...inviteForm, username: e.target.value })}
                  className={inputClass}
                />
              </div>
              <div>
                <label className="block text-sm text-foreground/80 mb-1">
                  {t('users.password')}
                </label>
                <input
                  type="password"
                  minLength={8}
                  required
                  value={inviteForm.password}
                  onChange={(e) => setInviteForm({ ...inviteForm, password: e.target.value })}
                  className={inputClass}
                />
              </div>
              <div className="grid grid-cols-2 gap-4">
                <div>
                  <label className="block text-sm text-foreground/80 mb-1">
                    {t('users.firstName')}
                  </label>
                  <input
                    type="text"
                    value={inviteForm.first_name}
                    onChange={(e) => setInviteForm({ ...inviteForm, first_name: e.target.value })}
                    className={inputClass}
                  />
                </div>
                <div>
                  <label className="block text-sm text-foreground/80 mb-1">
                    {t('users.lastName')}
                  </label>
                  <input
                    type="text"
                    value={inviteForm.last_name}
                    onChange={(e) => setInviteForm({ ...inviteForm, last_name: e.target.value })}
                    className={inputClass}
                  />
                </div>
              </div>
              <div>
                <label className="block text-sm text-foreground/80 mb-1">{t('users.role')}</label>
                <select
                  required
                  value={inviteForm.role_id}
                  onChange={(e) => setInviteForm({ ...inviteForm, role_id: e.target.value })}
                  aria-label={t('users.roleAriaSelect')}
                  className={inputClass}
                >
                  <option value="">{t('users.selectRole')}</option>
                  {roles.map((role) => (
                    <option key={role.id} value={role.id} disabled={!role.manageable}>
                      {role.name}
                    </option>
                  ))}
                </select>
              </div>
              <div className="flex gap-3 pt-2">
                <button
                  type="button"
                  onClick={() => setShowInviteModal(false)}
                  className={`${btnSecondary} flex-1`}
                >
                  {t('common.cancel')}
                </button>
                <button type="submit" className={`${btnPrimary} flex-1`}>
                  {t('common.create')}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
