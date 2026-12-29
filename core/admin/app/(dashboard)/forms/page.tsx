'use client';

import { useEffect, useState } from 'react';
import { useSearchParams } from 'next/navigation';
import { Plus, Inbox as InboxIcon, ClipboardList, RefreshCw, CheckCircle2 } from 'lucide-react';
import { useAccess } from '@/lib/access';
import { useI18n } from '@/lib/i18n';
import { labels } from '@/components/forms/labels';
import { api, type Catalog, type Form } from '@/components/forms/types';
import { Overview, Templates } from '@/components/forms/Overview';
import { Builder } from '@/components/forms/Builder';
import { Inbox } from '@/components/forms/Inbox';
import type { Template } from '@/components/forms/presets';
import {
  alertError,
  alertSuccess,
  btnPrimary,
  btnSecondary,
  pageTitleClass,
} from '@/components/ui';

export default function FormsPage() {
  const { can } = useAccess();
  const { t, locale } = useI18n();
  const l = labels[locale];
  const build = can('forms:manage');
  const read = can('leads:manage');
  const query = useSearchParams();
  const lead = query.get('lead');
  const [data, setData] = useState<Catalog>();
  const [revision, refresh] = useState(0);
  const [failed, setFailed] = useState(false);
  const [edit, setEdit] = useState<Form | Template>();
  const [templates, setTemplates] = useState(false);
  const [notice, setNotice] = useState('');
  const inbox = read && (!build || !!lead || query.get('tab') === 'leads');
  const formId = query.get('form') || '';
  function navigate(tab: 'forms' | 'leads', form = '', id = '', replace = false) {
    const url = new URL(window.location.href);
    url.search = '';
    if (tab === 'leads') url.searchParams.set('tab', 'leads');
    if (form) url.searchParams.set('form', form);
    if (id) url.searchParams.set('lead', id);
    window.history[replace ? 'replaceState' : 'pushState'](null, '', url.pathname + url.search);
    setTemplates(false);
    setNotice('');
  }
  useEffect(() => {
    const ctrl = new AbortController();
    setFailed(false);
    api<Catalog>('/api/forms', { signal: ctrl.signal })
      .then((result) => {
        if (!ctrl.signal.aborted) setData(result);
      })
      .catch(() => {
        if (!ctrl.signal.aborted) setFailed(true);
      });
    return () => ctrl.abort();
  }, [revision]);
  function start(value: Form | Template) {
    setNotice('');
    setEdit(value);
    setTemplates(false);
  }
  function changed() {
    refresh((n) => n + 1);
  }
  // A report can refer to an older form version. Always open the current definition.
  const builder = edit || data?.forms.find((form) => form.slug === query.get('builder'));
  if (build && builder && data)
    return (
      <Builder
        initial={builder}
        catalog={data}
        report={
          edit
            ? undefined
            : {
                locale: query.get('locale'),
                field: query.get('field'),
                version: Number(query.get('version')),
              }
        }
        close={(saved) => {
          setEdit(undefined);
          if (query.has('builder')) navigate('forms', '', '', true);
          if (saved) {
            setNotice(l.saved);
            changed();
          }
        }}
      />
    );
  return (
    <div className="min-w-0 space-y-5" data-testid="forms-panel">
      <header className="flex flex-wrap items-center justify-between gap-3">
        <h1 className={pageTitleClass}>
          {build && read ? l.workspace : read ? t('nav.leads') : t('nav.forms')}
        </h1>
        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            className={btnSecondary}
            title={t('dashboard.refresh')}
            aria-label={t('dashboard.refresh')}
            onClick={() => {
              changed();
              setNotice('');
            }}
          >
            <RefreshCw size={16} />
          </button>
          {build && data && (
            <button
              type="button"
              className={btnPrimary}
              data-testid="forms-create"
              onClick={() => {
                navigate('forms');
                setTemplates(true);
              }}
            >
              <Plus size={17} />
              {l.create}
            </button>
          )}
        </div>
      </header>
      {build && read && (
        <nav className="flex gap-6 border-b border-border" aria-label={l.workspace}>
          {(['forms', 'leads'] as const).map((tab) => {
            const Icon = tab === 'forms' ? ClipboardList : InboxIcon;
            const active = inbox === (tab === 'leads');
            const fresh = data?.forms.reduce((n, f) => n + (f.counts.new || 0), 0);
            return (
              <button
                key={tab}
                className={
                  '-mb-px inline-flex items-center gap-2 border-b-2 pb-3 text-sm font-semibold ' +
                  (active
                    ? 'border-primary text-primary'
                    : 'border-transparent text-muted hover:text-foreground')
                }
                aria-pressed={active}
                data-testid={'forms-tab-' + tab}
                onClick={() => {
                  navigate(tab);
                  changed();
                }}
              >
                <Icon size={16} />
                {t(tab === 'forms' ? 'nav.forms' : 'nav.leads')}
                {tab === 'leads' && !!fresh && (
                  <span className="rounded-md bg-primary/10 px-1.5 text-xs leading-5 text-primary">
                    {fresh}
                  </span>
                )}
              </button>
            );
          })}
        </nav>
      )}
      {failed && (
        <p className={alertError} role="alert">
          {l.failedAction}
        </p>
      )}
      {notice && (
        <div className={alertSuccess + ' flex items-center gap-2'} role="status">
          <CheckCircle2 size={16} />
          {notice}
        </div>
      )}
      {!data && !failed && (
        <p className="text-sm text-muted" role="status">
          {t('common.loading')}
        </p>
      )}
      {data &&
        (inbox ? (
          <Inbox
            catalog={data}
            initialForm={formId}
            leadId={lead}
            revision={revision}
            changed={changed}
            focus={(form, id, replace) => navigate('leads', form, id, replace)}
          />
        ) : (
          build && (
            <>
              {(templates || !data.forms.length) && (
                <Templates catalog={data} start={start} close={() => setTemplates(false)} />
              )}
              {!!data.forms.length && (
                <Overview
                  catalog={data}
                  start={start}
                  see={read ? (form) => navigate('leads', form) : undefined}
                />
              )}
            </>
          )
        ))}
    </div>
  );
}
