'use client';

import { useEffect, useState, FormEvent } from 'react';
import { useRouter } from 'next/navigation';
import { ArrowRight, Eye, EyeOff, LoaderCircle, Mail, KeyRound } from 'lucide-react';
import { AccentPicker } from '@/components/AccentPicker';
import { LoginIdentity } from '@/components/fleet/Identity';
import { EditorialArt } from '@/components/EditorialArt';
import ThemeToggle from '@/components/ThemeToggle';
import { workspaceLabels } from '@/lib/i18n/workspace';
import { notifyAccentChange } from '@/lib/accent-profile';
import { apiFetch, editorialView } from '@/lib/api';
import { accessFor } from '@/lib/access';
import { analyticsQuery, analyticsView } from '@/lib/analytics-view';
import { useI18n } from '@/lib/i18n';
import { alertError, btnPrimary, inputClass, labelClass } from '@/components/ui';
import LanguageSwitcher from '@/components/LanguageSwitcher';

export default function LoginPage() {
  const router = useRouter();
  const { t, locale } = useI18n();
  const labels = workspaceLabels(locale);
  const [visible, setVisible] = useState(false);
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(false);
  // Until React handles submit, the browser must not send the form as a GET.
  const [ready, setReady] = useState(false);
  useEffect(() => setReady(true), []);

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    setError('');
    setLoading(true);

    try {
      const response = await apiFetch('/api/auth/session/login', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ email, password }),
      });

      const data = await response.json();
      if (!response.ok || !data?.user?.id) {
        throw new Error(data.detail || t('login.loginFailed'));
      }

      notifyAccentChange();
      const query = new URLSearchParams(window.location.search);
      const project = query.get('site');
      const lead = query.get('lead');
      const tool = editorialView(query.get('view'), query);
      if (
        tool &&
        !(tool.name === 'translations' && data.user.fleet && !data.user.fleet.manage) &&
        accessFor(data.user).canVisit('/' + tool.name)
      ) {
        router.replace('/' + tool.name + (tool.params.size ? '?' + tool.params : ''));
        return;
      }
      if (query.get('view') === 'analytics' && data.user.permissions?.includes('analytics:read')) {
        const params = analyticsQuery(analyticsView(query));
        router.replace('/analytics' + (params ? '?' + params : ''));
        return;
      }
      if (
        query.get('view') === 'forms' &&
        (data.user.permissions?.includes('leads:manage') ||
          data.user.permissions?.includes('forms:manage'))
      ) {
        router.replace(
          '/forms' +
            (lead
              ? '?lead=' + encodeURIComponent(lead)
              : query.get('tab') === 'leads'
                ? '?tab=leads'
                : '')
        );
        return;
      }
      router.replace(
        data.user.fleet
          ? '/sites' + (project ? '?site=' + encodeURIComponent(project) : '')
          : '/dashboard'
      );
    } catch (err) {
      setError(err instanceof Error ? err.message : t('login.invalidCredentials'));
      setLoading(false);
    }
  };

  return (
    <main className="grid min-h-dvh bg-surface md:grid-cols-[47%_1fr]">
      <section className="relative hidden overflow-hidden bg-[var(--brand-pale)] p-8 dark:bg-[color-mix(in_srgb,var(--brand)_12%,var(--surface))] md:flex md:items-center md:justify-center">
        <div className="w-full max-w-[660px]">
          <EditorialArt />
        </div>
      </section>
      <div className="absolute start-3 top-6 flex max-w-[calc(100%-10.5rem)] items-center gap-2.5 font-bold text-base min-[380px]:text-xl tracking-[-0.045em] sm:start-9 sm:top-8">
        <LoginIdentity />
      </div>
      <div className="absolute end-3 top-6 flex items-center gap-1 sm:end-8 sm:top-8">
        <LanguageSwitcher />
        <AccentPicker locale={locale} />
        <ThemeToggle />
      </div>
      <section className="flex items-center justify-center px-6 pb-12 pt-24 sm:px-12 sm:py-28">
        <div className="w-full max-w-[392px]">
          <div className="mx-auto mb-4 w-40 md:hidden">
            <EditorialArt />
          </div>
          <h1 className="text-[2rem] font-bold leading-tight tracking-[-0.04em] xl:text-[2.25rem]">
            {t('login.welcomeBack')}
          </h1>
          <p className="mt-2.5 text-muted">{t('login.subtitle')}</p>
          {error && (
            <div data-testid="error-message" role="alert" className={`${alertError} mt-5`}>
              {error}
            </div>
          )}
          <form method="post" onSubmit={handleSubmit} className="mt-9 space-y-5">
            <div>
              <label htmlFor="email" className={labelClass}>
                {t('login.email')}
              </label>
              <div className="relative">
                <Mail
                  size={18}
                  className="pointer-events-none absolute start-4 top-1/2 -translate-y-1/2 text-muted"
                />
                <input
                  id="email"
                  disabled={!ready}
                  name="email"
                  type="email"
                  autoComplete="username"
                  required
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  className={`${inputClass} h-12 ps-11 text-[15px]`}
                  placeholder="you@example.com"
                />
              </div>
            </div>
            <div>
              <label htmlFor="password" className={labelClass}>
                {t('login.password')}
              </label>
              <div className="relative">
                <KeyRound
                  size={18}
                  className="pointer-events-none absolute start-4 top-1/2 -translate-y-1/2 text-muted"
                />
                <input
                  id="password"
                  disabled={!ready}
                  name="password"
                  type={visible ? 'text' : 'password'}
                  autoComplete="current-password"
                  required
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  className={`${inputClass} h-12 ps-11 pe-12 text-[15px]`}
                  placeholder="••••••••"
                />
                <button
                  type="button"
                  onClick={() => setVisible(!visible)}
                  className="absolute inset-y-1 end-1 grid w-10 place-items-center rounded-lg text-muted hover:bg-surface-muted hover:text-foreground"
                  aria-label={visible ? labels.hidePassword : labels.showPassword}
                >
                  {visible ? <EyeOff size={18} /> : <Eye size={18} />}
                </button>
              </div>
            </div>
            <div className="pt-2">
              <button
                type="submit"
                disabled={!ready || loading}
                className={`${btnPrimary} w-full min-h-12`}
              >
                {loading ? t('login.signingIn') : t('login.signIn')}
                {loading ? (
                  <LoaderCircle size={18} className="animate-spin" />
                ) : (
                  <ArrowRight size={18} className="rtl:rotate-180" />
                )}
              </button>
            </div>
          </form>
        </div>
      </section>
    </main>
  );
}
