'use client';

import { useEffect, useState } from 'react';
import Link from 'next/link';
import { Bell, Plus } from 'lucide-react';
import { apiFetch } from '@/lib/api';
import { useI18n } from '@/lib/i18n';
import {
  alertError,
  badgePrimary,
  btnPrimary,
  btnSmDanger,
  btnSmSecondary,
  cardClass,
  pageDescriptionClass,
  pageTitleClass,
} from '@/components/ui';

interface Webhook {
  id: string;
  url: string;
  events: string[];
  description: string | null;
  is_active: boolean;
  failure_count: number;
  last_success_at: string | null;
  last_failure_at: string | null;
  created_at: string;
}

export default function WebhooksPage() {
  const { t, locale } = useI18n();
  const [webhooks, setWebhooks] = useState<Webhook[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [_showCreateModal, _setShowCreateModal] = useState(false);
  const [availableEvents, setAvailableEvents] = useState<string[]>([]);

  const fetchWebhooks = async () => {
    try {
      const res = await apiFetch(`/api/webhooks`);
      if (!res.ok) throw new Error(t('webhooks.fetchError'));
      const data = await res.json();
      setWebhooks(data.items || []);
    } catch (err) {
      setError(err instanceof Error ? err.message : t('webhooks.loadFailed'));
    } finally {
      setLoading(false);
    }
  };

  const fetchEvents = async () => {
    try {
      const res = await apiFetch(`/api/webhooks/events`);
      if (res.ok) {
        const data = await res.json();
        setAvailableEvents(data);
      }
    } catch (err) {
      console.error('Failed to fetch events:', err);
    }
  };

  useEffect(() => {
    fetchWebhooks();
    fetchEvents();
  }, []);

  const handleDelete = async (id: string) => {
    if (!confirm(t('webhooks.confirmDelete'))) return;

    try {
      const res = await apiFetch(`/api/webhooks/${id}`, {
        method: 'DELETE',
      });
      if (res.ok) {
        fetchWebhooks();
      }
    } catch (err) {
      alert(t('webhooks.deleteFailed'));
    }
  };

  const handleTest = async (id: string) => {
    try {
      const res = await apiFetch(`/api/webhooks/${id}/test`, {
        method: 'POST',
      });
      const data = await res.json();
      if (data.success) {
        alert(t('webhooks.testSent'));
      } else {
        alert(t('webhooks.testFailed', { error: data.error || t('webhooks.unknownError') }));
      }
      fetchWebhooks();
    } catch (err) {
      alert(t('webhooks.sendFailed'));
    }
  };

  return (
    <div>
      <div className="flex flex-col items-stretch gap-4 sm:flex-row sm:items-center sm:justify-between mb-8">
        <div>
          <h1 className={pageTitleClass}>{t('webhooks.title')}</h1>
          <p className={pageDescriptionClass}>{t('webhooks.subtitle')}</p>
        </div>
        <Link href="/settings/webhooks/new" className={btnPrimary}>
          <Plus className="w-4 h-4" />
          {t('webhooks.addWebhook')}
        </Link>
      </div>

      {error && <div className={`mb-6 ${alertError}`}>{error}</div>}

      {loading ? (
        <div className="text-center py-12 text-muted">{t('common.loading')}</div>
      ) : webhooks.length === 0 ? (
        <div className="text-center py-12">
          <Bell className="w-12 h-12 text-muted/40 mx-auto mb-4" />
          <p className="text-muted mb-4">{t('webhooks.empty')}</p>
          <Link href="/settings/webhooks/new" className="text-primary hover:underline">
            {t('webhooks.emptyCta')}
          </Link>
        </div>
      ) : (
        <div className="space-y-4">
          {webhooks.map((webhook) => (
            <div key={webhook.id} className={`${cardClass} p-6`}>
              <div className="flex items-start justify-between gap-4 flex-wrap">
                <div className="flex-1 min-w-0">
                  <div className="flex items-center gap-3 mb-2">
                    <span
                      className={`w-2 h-2 rounded-full shrink-0 ${
                        webhook.is_active ? 'bg-success' : 'bg-muted/50'
                      }`}
                    />
                    <code className="text-foreground font-mono text-sm bg-foreground/5 px-2 py-1 rounded-md break-all">
                      {webhook.url}
                    </code>
                  </div>

                  {webhook.description && (
                    <p className="text-muted text-sm mb-3">{webhook.description}</p>
                  )}

                  <div className="flex flex-wrap gap-2 mb-3">
                    {webhook.events.map((event) => (
                      <span key={event} className={badgePrimary}>
                        {event}
                      </span>
                    ))}
                  </div>

                  <div className="flex flex-wrap items-center gap-4 text-xs text-muted">
                    {webhook.last_success_at && (
                      <span className="text-success">
                        {t('webhooks.lastSuccess', {
                          date: new Date(webhook.last_success_at).toLocaleString(locale),
                        })}
                      </span>
                    )}
                    {webhook.failure_count > 0 && (
                      <span className="text-danger">
                        {t('webhooks.failures', { count: webhook.failure_count })}
                      </span>
                    )}
                  </div>
                </div>

                <div className="flex flex-wrap items-center gap-2">
                  <button onClick={() => handleTest(webhook.id)} className={btnSmSecondary}>
                    {t('webhooks.test')}
                  </button>
                  <Link href={`/settings/webhooks/${webhook.id}`} className={btnSmSecondary}>
                    {t('common.edit')}
                  </Link>
                  <button onClick={() => handleDelete(webhook.id)} className={btnSmDanger}>
                    {t('common.delete')}
                  </button>
                </div>
              </div>
            </div>
          ))}
        </div>
      )}

      <div className={`mt-8 ${cardClass} p-6`}>
        <h2 className="text-lg font-semibold text-foreground mb-4">
          {t('webhooks.availableEvents')}
        </h2>
        <div className="grid grid-cols-[repeat(auto-fit,minmax(min(100%,13rem),1fr))] gap-x-3 gap-y-2">
          {availableEvents.map((event) => (
            <div
              key={event}
              className="rounded-lg bg-surface-muted px-3 py-2 font-mono text-xs text-muted [overflow-wrap:anywhere]"
            >
              {event}
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
