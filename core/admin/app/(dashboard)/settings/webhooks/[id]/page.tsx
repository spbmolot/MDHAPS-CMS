'use client';

import { useEffect, useState } from 'react';
import { useRouter, useParams } from 'next/navigation';
import Link from 'next/link';
import { CircleCheckBig } from 'lucide-react';
import { apiFetch } from '@/lib/api';
import { useT } from '@/lib/i18n';
import {
  alertError,
  btnPrimary,
  btnSecondary,
  cardClass,
  inputClass,
  labelClass,
  pageDescriptionClass,
  pageTitleClass,
} from '@/components/ui';

export default function WebhookEditPage() {
  const t = useT();
  const router = useRouter();
  const params = useParams();
  const id = params.id as string;
  const isNew = id === 'new';

  const [url, setUrl] = useState('');
  const [description, setDescription] = useState('');
  const [selectedEvents, setSelectedEvents] = useState<string[]>([]);
  const [availableEvents, setAvailableEvents] = useState<string[]>([]);
  const [isActive, setIsActive] = useState(true);
  const [loading, setLoading] = useState(!isNew);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [secret, setSecret] = useState<string | null>(null);

  useEffect(() => {
    fetchEvents();
    if (!isNew) {
      fetchWebhook();
    }
  }, [id]);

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

  const fetchWebhook = async () => {
    try {
      const res = await apiFetch(`/api/webhooks/${id}`);
      if (!res.ok) throw new Error(t('webhookEdit.notFound'));
      const data = await res.json();
      setUrl(data.url);
      setDescription(data.description || '');
      setSelectedEvents(data.events);
      setIsActive(data.is_active);
    } catch (err) {
      setError(err instanceof Error ? err.message : t('webhookEdit.loadFailed'));
    } finally {
      setLoading(false);
    }
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (selectedEvents.length === 0) {
      setError(t('webhookEdit.selectOneEvent'));
      return;
    }

    setSaving(true);
    setError(null);

    try {
      const endpoint = isNew ? `/api/webhooks` : `/api/webhooks/${id}`;

      const res = await apiFetch(endpoint, {
        method: isNew ? 'POST' : 'PUT',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({
          url,
          description: description || null,
          events: selectedEvents,
          is_active: isActive,
        }),
      });

      if (!res.ok) {
        const data = await res.json();
        throw new Error(data.detail || t('webhookEdit.saveFailed'));
      }

      const data = await res.json();

      if (isNew && data.secret) {
        setSecret(data.secret);
      } else {
        router.push('/settings/webhooks');
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : t('webhookEdit.saveFailed'));
    } finally {
      setSaving(false);
    }
  };

  const toggleEvent = (event: string) => {
    setSelectedEvents((prev) =>
      prev.includes(event) ? prev.filter((e) => e !== event) : [...prev, event]
    );
  };

  const selectAllEvents = () => {
    setSelectedEvents(availableEvents);
  };

  const clearAllEvents = () => {
    setSelectedEvents([]);
  };

  if (loading) {
    return <div className="text-center py-12 text-muted">{t('common.loading')}</div>;
  }

  if (secret) {
    return (
      <div className="max-w-2xl mx-auto">
        <div className="bg-success/10 border border-success/30 rounded-xl p-6 mb-6">
          <h2 className="text-xl font-bold text-success mb-4 flex items-center gap-2">
            <CircleCheckBig className="w-6 h-6" />
            {t('webhookEdit.created')}
          </h2>
          <p className="text-foreground/80 mb-4">{t('webhookEdit.secretHelp')}</p>
          <code className="block p-4 bg-background border border-border rounded-lg text-success font-mono text-sm break-all">
            {secret}
          </code>
          <p className="text-muted text-sm mt-4">{t('webhookEdit.secretUsage')}</p>
        </div>
        <Link href="/settings/webhooks" className={btnPrimary}>
          {t('webhookEdit.done')}
        </Link>
      </div>
    );
  }

  return (
    <div className="max-w-2xl mx-auto">
      <div className="flex items-center justify-between mb-8">
        <div>
          <h1 className={pageTitleClass}>
            {isNew ? t('webhookEdit.createTitle') : t('webhookEdit.editTitle')}
          </h1>
          <p className={pageDescriptionClass}>
            {isNew ? t('webhookEdit.createSubtitle') : t('webhookEdit.editSubtitle')}
          </p>
        </div>
        <Link href="/settings/webhooks" className={btnSecondary}>
          {t('common.cancel')}
        </Link>
      </div>

      {error && <div className={`mb-6 ${alertError}`}>{error}</div>}

      <form onSubmit={handleSubmit} className="space-y-6">
        <div className={`${cardClass} p-6 space-y-4`}>
          <div>
            <label className={labelClass}>{t('webhookEdit.endpointUrl')}</label>
            <input
              type="url"
              required
              value={url}
              onChange={(e) => setUrl(e.target.value)}
              className={inputClass}
              placeholder="https://your-server.com/webhook"
            />
          </div>

          <div>
            <label className={labelClass}>{t('webhookEdit.description')}</label>
            <input
              type="text"
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              className={inputClass}
              placeholder={t('webhookEdit.descriptionPlaceholder')}
            />
          </div>

          <div className="flex items-center justify-between py-3 border-t border-border/60">
            <div>
              <div className="font-medium text-foreground">{t('common.active')}</div>
              <div className="text-sm text-muted">{t('webhookEdit.activeHelp')}</div>
            </div>
            <label className="relative inline-flex items-center cursor-pointer">
              <input
                type="checkbox"
                checked={isActive}
                onChange={(e) => setIsActive(e.target.checked)}
                aria-label={t('webhookEdit.activeAria')}
                className="sr-only peer"
              />
              <div className="w-11 h-6 bg-foreground/15 peer-focus:outline-none peer-focus:ring-2 peer-focus:ring-ring rounded-full peer peer-checked:after:translate-x-full after:content-[''] after:absolute after:top-[2px] after:left-[2px] after:bg-primary-foreground after:rounded-full after:h-5 after:w-5 after:transition-all after:shadow-sm peer-checked:bg-primary transition-colors"></div>
            </label>
          </div>
        </div>

        <div className={`${cardClass} p-6`}>
          <div className="flex items-center justify-between mb-4">
            <h2 className="text-lg font-semibold text-foreground">{t('webhookEdit.events')}</h2>
            <div className="flex gap-2">
              <button
                type="button"
                onClick={selectAllEvents}
                className="text-sm text-primary hover:underline"
              >
                {t('webhookEdit.selectAll')}
              </button>
              <span className="text-muted/40">|</span>
              <button
                type="button"
                onClick={clearAllEvents}
                className="text-sm text-muted hover:underline"
              >
                {t('webhookEdit.clear')}
              </button>
            </div>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
            {availableEvents.map((event) => (
              <label
                key={event}
                className={`flex items-center gap-3 p-3 rounded-lg cursor-pointer transition-colors ${
                  selectedEvents.includes(event)
                    ? 'bg-primary/10 border border-primary/40'
                    : 'bg-surface-muted/50 border border-border/60 hover:border-border-strong'
                }`}
              >
                <input
                  type="checkbox"
                  checked={selectedEvents.includes(event)}
                  onChange={() => toggleEvent(event)}
                  className="h-4 w-4 accent-primary"
                />
                <span className="text-sm text-foreground font-mono">{event}</span>
              </label>
            ))}
          </div>

          {selectedEvents.length === 0 && (
            <p className="text-danger text-sm mt-4">{t('webhookEdit.selectOneEvent')}</p>
          )}
        </div>

        <div className="flex items-center justify-end gap-4">
          <Link href="/settings/webhooks" className={btnSecondary}>
            {t('common.cancel')}
          </Link>
          <button
            type="submit"
            disabled={saving || selectedEvents.length === 0}
            className={btnPrimary}
          >
            {saving
              ? t('common.saving')
              : isNew
                ? t('webhookEdit.create')
                : t('common.saveChanges')}
          </button>
        </div>
      </form>
    </div>
  );
}
