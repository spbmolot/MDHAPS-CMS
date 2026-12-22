'use client';

import { useState, FormEvent } from 'react';
import { useAccess, permissionLabel } from '@/lib/access';
import { apiFetch } from '@/lib/api';
import { useI18n } from '@/lib/i18n';
import { ProfileAccent } from '@/components/ProfileAccent';
import {
  btnPrimary,
  cardClass,
  inputClass,
  labelClass,
  pageDescriptionClass,
  pageTitleClass,
} from '@/components/ui';

export default function ProfilePage() {
  const { t, locale } = useI18n();
  const { account: me } = useAccess();
  const [currentPassword, setCurrentPassword] = useState('');
  const [newPassword, setNewPassword] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');
  const [saving, setSaving] = useState(false);
  const [message, setMessage] = useState<{ ok: boolean; text: string } | null>(null);

  const handleChangePassword = async (e: FormEvent) => {
    e.preventDefault();
    if (newPassword !== confirmPassword) {
      setMessage({ ok: false, text: t('profile.mismatch') });
      return;
    }

    setSaving(true);
    setMessage(null);
    try {
      const res = await apiFetch('/api/auth/session/change-password', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ current_password: currentPassword, new_password: newPassword }),
      });
      const data = await res.json().catch(() => ({}));
      if (!res.ok) {
        const detail = Array.isArray(data.detail)
          ? data.detail.map((d: { msg: string }) => d.msg).join('; ')
          : data.detail;
        throw new Error(detail || t('profile.failed'));
      }
      setCurrentPassword('');
      setNewPassword('');
      setConfirmPassword('');
      setMessage({ ok: true, text: t('profile.changed') });
    } catch (err) {
      setMessage({ ok: false, text: err instanceof Error ? err.message : t('profile.failed') });
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="space-y-6 max-w-2xl">
      <div>
        <h1 className={pageTitleClass}>{t('profile.title')}</h1>
        <p className={pageDescriptionClass}>{t('profile.subtitle')}</p>
      </div>

      <ProfileAccent />

      <div className={`${cardClass} p-6`}>
        <h2 className="text-lg font-semibold text-foreground mb-4">{t('profile.account')}</h2>
        <dl className="grid gap-x-6 gap-y-2.5 text-sm text-foreground sm:grid-cols-[max-content_minmax(0,1fr)] [&>dd]:min-w-0">
          <dt className="text-muted">{t('profile.email')}</dt>
          <dd data-testid="profile-email">{me.email}</dd>
          <dt className="text-muted">{t('profile.username')}</dt>
          <dd>{me.username}</dd>
          <dt className="text-muted">{t('profile.name')}</dt>
          <dd>{[me.first_name, me.last_name].filter(Boolean).join(' ') || '—'}</dd>
          <dt className="text-muted">{t('profile.role')}</dt>
          <dd>{me.role}</dd>
          <dt className="text-muted">{t('profile.memberSince')}</dt>
          <dd>{new Date(me.created_at).toLocaleDateString(locale)}</dd>
        </dl>
        <h3 className="mt-5 text-sm font-medium">{t('users.permissions')}</h3>
        <ul className="flex flex-wrap gap-2 mt-2">
          {me.permissions.map((key) => (
            <li
              className="text-xs px-2 py-1 rounded-md bg-primary/10 text-primary"
              key={key}
              title={key}
            >
              {permissionLabel(key, t)}
            </li>
          ))}
        </ul>
      </div>

      <form onSubmit={handleChangePassword} className={`${cardClass} p-6 space-y-4`}>
        <h2 className="text-lg font-semibold text-foreground">{t('profile.changePassword')}</h2>

        {message && (
          <div
            className={`p-3 rounded-lg border text-sm ${
              message.ok
                ? 'bg-success/10 border-success/30 text-success'
                : 'bg-danger/10 border-danger/30 text-danger'
            }`}
          >
            {message.text}
          </div>
        )}

        <div>
          <label htmlFor="current-password" className={labelClass}>
            {t('profile.currentPassword')}
          </label>
          <input
            id="current-password"
            type="password"
            required
            autoComplete="current-password"
            value={currentPassword}
            onChange={(e) => setCurrentPassword(e.target.value)}
            className={inputClass}
          />
        </div>
        <div>
          <label htmlFor="new-password" className={labelClass}>
            {t('profile.newPassword')}
          </label>
          <input
            id="new-password"
            type="password"
            required
            minLength={8}
            maxLength={72}
            autoComplete="new-password"
            value={newPassword}
            onChange={(e) => setNewPassword(e.target.value)}
            className={inputClass}
          />
          <p className="text-sm text-muted mt-1.5">{t('profile.passwordHint')}</p>
        </div>
        <div>
          <label htmlFor="confirm-password" className={labelClass}>
            {t('profile.repeatPassword')}
          </label>
          <input
            id="confirm-password"
            type="password"
            required
            autoComplete="new-password"
            value={confirmPassword}
            onChange={(e) => setConfirmPassword(e.target.value)}
            className={inputClass}
          />
        </div>

        <button type="submit" disabled={saving} className={btnPrimary}>
          {saving ? t('common.saving') : t('profile.changePassword')}
        </button>
      </form>
    </div>
  );
}
