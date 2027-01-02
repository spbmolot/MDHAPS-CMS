'use client';

import Link from 'next/link';
import { usePathname } from 'next/navigation';
import { useEffect, useMemo, useRef, useState } from 'react';
import {
  BarChart3,
  CalendarDays,
  FileInput,
  FlaskConical,
  Network,
  SearchCheck,
  ClipboardCheck,
  FileText,
  ClipboardList,
  Image as ImageIcon,
  Languages,
  PanelsTopLeft,
  LayoutDashboard,
  LogOut,
  Menu,
  MessageSquare,
  Palette,
  Plug,
  Settings,
  Users,
  X,
  ChevronRight,
  CircleAlert,
  CircleUserRound,
  PanelLeft,
  Plus,
} from 'lucide-react';
import { connectProfile, notifyAccentChange, useAccentProfile } from '@/lib/accent-profile';
import { apiFetch, BASE_PATH } from '@/lib/api';
import { accessFor, AccessContext, type Account } from '@/lib/access';
import { useI18n, useT } from '@/lib/i18n';
import { profileAccentLabels } from '@/lib/i18n/profileAccent';
import { workspaceLabels } from '@/lib/i18n/workspace';
import { AccentPicker } from '@/components/AccentPicker';
import { AgencyMark, brandChanged } from '@/components/fleet/Identity';
import { SectionFinder, type NavItem } from '@/components/SectionFinder';
import ThemeToggle from '@/components/ThemeToggle';
import LanguageSwitcher from '@/components/LanguageSwitcher';
import { btnSmSecondary } from '@/components/ui';

const MAIN_NAV: NavItem[] = [
  { href: '/sites', labelKey: 'nav.sites', icon: PanelsTopLeft },
  { href: '/dashboard', labelKey: 'nav.dashboard', icon: LayoutDashboard },
  { href: '/content', labelKey: 'nav.content', icon: FileText },
  { href: '/calendar', labelKey: 'nav.calendar', icon: CalendarDays },
  { href: '/translations', labelKey: 'translations.title', icon: Languages },
  { href: '/comments', labelKey: 'nav.comments', icon: MessageSquare },
  { href: '/forms', labelKey: 'nav.forms', icon: ClipboardList },
  { href: '/media', labelKey: 'nav.media', icon: ImageIcon },
  { href: '/analytics', labelKey: 'nav.analytics', icon: BarChart3 },
  { href: '/launch', labelKey: 'nav.launch', icon: ClipboardCheck },
  { href: '/audit', labelKey: 'nav.seoAudit', icon: SearchCheck },
  { href: '/dependencies', labelKey: 'nav.dependencies', icon: Network },
];

const CONFIG_NAV: NavItem[] = [
  { href: '/transfer', labelKey: 'nav.transfer', icon: FileInput },
  { href: '/sandbox', labelKey: 'nav.sandbox', icon: FlaskConical },
  { href: '/settings', labelKey: 'nav.settings', icon: Settings },
  { href: '/appearance', labelKey: 'nav.appearance', icon: Palette },
  { href: '/plugins', labelKey: 'nav.plugins', icon: Plug },
  { href: '/users', labelKey: 'nav.users', icon: Users },
];

export default function DashboardLayout({ children }: { children: React.ReactNode }) {
  const { t, locale } = useI18n();
  const labels = workspaceLabels(locale);
  const trigger = useRef<HTMLButtonElement>(null);
  const close = useRef<HTMLButtonElement>(null);
  const pathname = usePathname();
  const [account, setAccount] = useState<Account | null>(null);
  const [failed, setFailed] = useState(false);
  const access = useMemo(() => account && accessFor(account), [account]);
  const [sidebarOpen, setSidebarOpen] = useState(false);

  useEffect(connectProfile, []);

  useEffect(() => {
    let current = true;
    const load = async () => {
      try {
        const response = await apiFetch('/api/auth/me');
        if (!response.ok) throw new Error();
        const user: Account = await response.json();
        if (!Array.isArray(user.permissions)) throw new Error();
        if (current) setAccount(user);
      } catch {
        // Do not discard a draft on a transient failure when refocusing a tab.
        if (current) setFailed(true);
      }
    };
    void load();
    window.addEventListener('focus', load);
    window.addEventListener(brandChanged, load);
    return () => {
      current = false;
      window.removeEventListener('focus', load);
      window.removeEventListener(brandChanged, load);
    };
  }, []);

  useEffect(() => {
    if (!sidebarOpen) return;
    const desktop = window.matchMedia('(min-width:1024px)');
    function dismiss() {
      setSidebarOpen(false);
      if (!desktop.matches) requestAnimationFrame(() => trigger.current?.focus());
    }
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') dismiss();
    };
    const previous = document.body.style.overflow;
    document.body.style.overflow = 'hidden';
    close.current?.focus();
    desktop.addEventListener('change', dismiss);
    window.addEventListener('keydown', onKey);
    return () => {
      document.body.style.overflow = previous;
      desktop.removeEventListener('change', dismiss);
      window.removeEventListener('keydown', onKey);
    };
  }, [sidebarOpen]);

  const handleLogout = async () => {
    try {
      const result = await apiFetch('/api/auth/session/logout', { method: 'POST' });
      if (!result.ok) throw new Error();
      notifyAccentChange();
      window.location.replace(`${BASE_PATH}/login`);
    } catch {
      // An HttpOnly cookie can only be cleared by the server.
      window.alert(t('nav.logoutFailed'));
    }
  };

  const fleet = account?.fleet;
  useEffect(() => {
    if (!fleet) return;
    const old = document.title;
    document.title = fleet.brand.name + ' · ' + t('nav.adminPanel');
    return () => {
      document.title = old;
    };
  }, [fleet, t]);
  useEffect(() => {
    if (fleet && !fleet.manage && pathname === '/dashboard') {
      window.location.replace(BASE_PATH + '/sites');
    }
  }, [fleet, pathname]);

  // Show loading state while checking auth
  if (!access) {
    return failed ? (
      <div role="alert" className="p-8 text-center">
        {t('access.loadFailed')}{' '}
        <button className="text-primary underline" onClick={() => window.location.reload()}>
          {t('dashboard.refresh')}
        </button>
      </div>
    ) : null;
  }
  const main = MAIN_NAV.filter((item) => access.canVisit(item.href));
  const config = CONFIG_NAV.filter((item) => access.canVisit(item.href));
  const items: NavItem[] = [
    ...main,
    ...config,
    { href: '/profile', labelKey: 'nav.profile', icon: CircleUserRound },
  ];
  const current = items.find(({ href }) => pathname === href || pathname.startsWith(href + '/'));
  const name =
    [access.account.first_name, access.account.last_name].filter(Boolean).join(' ') ||
    access.account.username;
  const initials = name
    .split(/\s+/)
    .slice(0, 2)
    .map((part) => part[0])
    .join('')
    .toUpperCase();
  const links = (group: NavItem[]) =>
    group.map((item) => (
      <NavLink key={item.href} item={item} onNavigate={() => setSidebarOpen(false)} />
    ));
  return (
    <div className="min-h-dvh bg-background text-foreground">
      <aside
        id="workspace-sidebar"
        role={sidebarOpen ? 'dialog' : undefined}
        aria-modal={sidebarOpen || undefined}
        aria-label={t('nav.adminPanel')}
        className={`fixed inset-y-0 start-0 z-40 flex w-[min(85vw,248px)] flex-col border-e border-border bg-surface motion-safe:transition-[transform,visibility] duration-200 lg:visible lg:translate-x-0 lg:rtl:translate-x-0 ${
          sidebarOpen ? 'translate-x-0 visible' : '-translate-x-full rtl:translate-x-full invisible'
        }`}
      >
        <div className="flex h-[68px] shrink-0 items-center gap-2 px-6">
          <Link
            href={fleet ? '/sites' : '/dashboard'}
            onClick={() => setSidebarOpen(false)}
            className="inline-flex min-w-0 items-center gap-2 rounded-md text-[1.22rem] font-bold tracking-[-0.045em]"
          >
            <AgencyMark brand={fleet?.brand} />
          </Link>
          <button
            type="button"
            ref={close}
            onClick={() => {
              setSidebarOpen(false);
              requestAnimationFrame(() => trigger.current?.focus());
            }}
            aria-label={t('nav.closeMenu')}
            className="ms-auto rounded-lg p-2 text-muted hover:bg-surface-muted lg:hidden"
          >
            <X size={19} />
          </button>
        </div>
        <nav className="flex-1 overflow-y-auto px-4 py-6">
          <div className="mb-3 px-3 text-[11px] font-semibold tracking-[0.075em] uppercase text-muted">
            {labels.workspace}
          </div>
          <div className="space-y-1">{links(main)}</div>
          {config.length > 0 && (
            <div className="mt-7">
              <div className="mb-3 px-3 text-[11px] font-semibold uppercase tracking-[0.075em] text-muted">
                {t('nav.configuration')}
              </div>
              <div className="space-y-1">{links(config)}</div>
            </div>
          )}
        </nav>
        <div className="m-4 mb-5 flex items-center gap-1 border-t border-border pt-4">
          <Link
            href="/profile"
            aria-label={t('nav.profile')}
            title={t('nav.profile')}
            onClick={() => setSidebarOpen(false)}
            className="flex min-w-0 flex-1 items-center gap-2.5 rounded-xl p-1.5 hover:bg-surface-muted"
          >
            <span className="grid size-9 shrink-0 place-items-center rounded-full bg-[var(--brand-pale)] text-sm font-bold text-[color:var(--brand-ink)]">
              {initials}
            </span>
            <div className="min-w-0">
              <div className="truncate text-sm font-semibold">{name}</div>
              <div className="truncate text-xs text-muted">{access.account.email}</div>
            </div>
          </Link>
          <button
            type="button"
            onClick={handleLogout}
            data-testid="logout-button"
            aria-label={t('nav.logout')}
            title={t('nav.logout')}
            className="rounded-lg p-2 text-muted transition-colors hover:text-danger hover:bg-danger/10"
          >
            <LogOut size={18} className="rtl:rotate-180" />
          </button>
        </div>
      </aside>
      {sidebarOpen && (
        <div
          aria-hidden="true"
          className="fixed inset-0 z-30 bg-black/40 backdrop-blur-sm lg:hidden"
          onClick={() => {
            setSidebarOpen(false);
            requestAnimationFrame(() => trigger.current?.focus());
          }}
        />
      )}
      <div className="flex min-h-dvh flex-col lg:ps-[248px]" inert={sidebarOpen}>
        <AccessContext.Provider value={access}>
          <header className="sticky top-0 z-20 border-b border-border bg-surface/95 backdrop-blur-md">
            <div className="mx-auto flex h-[67px] max-w-[1500px] items-center gap-1 px-4 sm:gap-2 sm:px-6 xl:px-9">
              <button
                type="button"
                ref={trigger}
                aria-label={t('nav.openMenu')}
                aria-expanded={sidebarOpen}
                aria-controls="workspace-sidebar"
                className="p-2 -ms-2 rounded-lg text-muted hover:bg-surface-muted lg:hidden"
                onClick={() => setSidebarOpen(true)}
              >
                <Menu size={21} />
              </button>
              <div className="me-auto flex min-w-0 items-center gap-3 text-sm max-[375px]:[&>span]:hidden">
                <PanelLeft size={17} className="hidden shrink-0 text-muted lg:block" />
                <span className="hidden shrink-0 text-muted xl:inline">{t('nav.adminPanel')}</span>
                <ChevronRight
                  size={15}
                  className="hidden shrink-0 text-muted/60 xl:inline rtl:rotate-180"
                />
                {current && <span className="truncate font-semibold">{t(current.labelKey)}</span>}
              </div>
              <SectionFinder items={items} />
              <div className="hidden h-5 border-e border-border sm:mx-2 sm:block" />
              <LanguageSwitcher />
              <AccentPicker locale={locale} />
              <ThemeToggle />
              {access.canCreate &&
                pathname !== '/sites' &&
                pathname !== '/forms' &&
                pathname !== '/dashboard' &&
                !pathname.startsWith('/content') && (
                  <Link
                    href="/content/new?type=post"
                    aria-label={t('dashboard.createContent')}
                    title={t('dashboard.createContent')}
                    className="ms-1 hidden size-9 place-items-center rounded-[10px] bg-primary text-primary-foreground hover:bg-primary-hover sm:grid"
                  >
                    <Plus size={20} />
                  </Link>
                )}
            </div>
            {current?.href !== '/profile' && <PreferenceError />}
          </header>
          <main
            key={access.account.id}
            className="mx-auto w-full min-w-0 max-w-[1500px] flex-1 px-4 py-6 sm:px-6 sm:py-8 xl:px-9"
          >
            {access.canVisit(pathname) ? (
              children
            ) : (
              <div
                role="alert"
                className="py-10 text-center text-muted"
                data-testid="access-denied"
              >
                {t('access.denied')}
              </div>
            )}
          </main>
        </AccessContext.Provider>
      </div>
    </div>
  );
}

function PreferenceError() {
  const { locale } = useI18n();
  const { profile, status, preferenceError, retry } = useAccentProfile();
  // A failed initial read also needs a way to unlock the controls. The palette
  // reports color-only errors itself, and /profile owns its own retry action.
  if (!preferenceError && (profile || status !== 'error')) return null;
  const labels = profileAccentLabels[locale];

  return (
    <div data-testid="preference-error" className="border-t border-danger/20 bg-danger/5">
      <div className="mx-auto flex max-w-[1500px] items-center justify-end gap-3 px-4 py-1.5 text-sm sm:px-6 xl:px-9">
        <p
          id="preference-error-message"
          role="alert"
          className="flex min-w-0 items-center gap-2 text-start text-danger"
        >
          <CircleAlert size={16} aria-hidden="true" className="shrink-0" />
          <span className="min-w-0 [overflow-wrap:anywhere]">{labels.error}</span>
        </p>
        <button
          type="button"
          aria-describedby="preference-error-message"
          onClick={retry}
          className={`${btnSmSecondary} min-h-9 max-w-[45%] shrink-0 [overflow-wrap:anywhere]`}
        >
          {labels.retry}
        </button>
      </div>
    </div>
  );
}

function NavLink({ item, onNavigate }: { item: NavItem; onNavigate: () => void }) {
  const pathname = usePathname();
  const t = useT();
  const active =
    item.href === '/dashboard' ? pathname === '/dashboard' : pathname.startsWith(item.href);
  const Icon = item.icon;

  return (
    <Link
      href={item.href}
      onClick={onNavigate}
      aria-current={active ? 'page' : undefined}
      className={`flex items-center gap-3.5 px-3.5 py-2.5 min-h-11 rounded-[10px] text-sm transition-colors ${
        active
          ? 'bg-primary/10 text-primary font-semibold'
          : 'text-foreground/80 font-medium hover:bg-surface-muted hover:text-foreground'
      }`}
    >
      <Icon className={`w-[18px] h-[18px] shrink-0 ${active ? 'text-primary' : ''}`} />
      {t(item.labelKey)}
    </Link>
  );
}
