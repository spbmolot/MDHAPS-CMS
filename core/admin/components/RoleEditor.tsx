'use client';

import { useEffect, useRef, useState, type FormEvent } from 'react';
import { X } from 'lucide-react';
import { apiFetch } from '@/lib/api';
import { permissionLabel } from '@/lib/access';
import { parseApiErrorResponse } from '@/lib/apiError';
import { useT } from '@/lib/i18n';
import {
  alertError,
  btnPrimary,
  btnSecondary,
  cardClass,
  checkboxClass,
  inputClass,
  labelClass,
} from '@/components/ui';

export interface Role {
  id: string;
  name: string;
  description: string | null;
  permissions: string[];
  system: boolean;
  manageable: boolean;
}

export interface RoleDirectory {
  items: Role[];
  grantable_permissions: string[];
  available_permissions: string[];
  implied_permissions: Record<string, string[]>;
}

interface Props {
  role: Role | null;
  directory: RoleDirectory;
  onSaved: () => void;
  onClose: () => void;
}

export default function RoleEditor({ role, directory, onSaved, onClose }: Props) {
  const t = useT();
  const dialog = useRef<HTMLDialogElement>(null);
  const [name, setName] = useState(role?.name ?? '');
  const [description, setDescription] = useState(role?.description ?? '');
  const [selected, setSelected] = useState(() => [...new Set(role?.permissions ?? [])]);
  const obsolete = selected.filter((code) => !directory.available_permissions.includes(code));
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState('');
  const implied = new Set(selected.flatMap((code) => directory.implied_permissions[code] ?? []));

  useEffect(() => {
    const el = dialog.current!;
    el.showModal();
    return () => el.close();
  }, []);

  async function save(event: FormEvent) {
    event.preventDefault();
    if (!name.trim() || saving) return;
    setError('');
    setSaving(true);
    try {
      const res = await apiFetch(role ? '/api/admin/roles/' + role.id : '/api/admin/roles', {
        method: role ? 'PATCH' : 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          name: role ? undefined : name.trim(),
          description: description.trim() || null,
          permissions: selected,
        }),
      });
      if (!res.ok) {
        setError((await parseApiErrorResponse(res, t('access.failed'))).message);
        return;
      }
      const saved: Role = await res.json();
      if (!saved.id) throw new Error(t('access.failed'));
      onSaved();
    } catch {
      setError(t('access.failed'));
    } finally {
      setSaving(false);
    }
  }

  return (
    <dialog
      ref={dialog}
      aria-labelledby="role-heading"
      onCancel={(e) => {
        e.preventDefault();
        if (!saving) onClose();
      }}
      className={`${cardClass} max-w-3xl w-[94vw] max-h-[90vh] p-0 shadow-pop text-foreground backdrop:bg-black/60`}
    >
      <form onSubmit={save} className="flex flex-col max-h-[90vh]">
        <div className="p-5 flex justify-between items-center border-b border-border">
          <h2 className="text-xl font-semibold" id="role-heading">
            {role ? t('users.editRoleAria') : t('users.createCustomRole')}
          </h2>
          <button type="button" aria-label={t('common.close')} onClick={onClose} disabled={saving}>
            <X className="w-5 h-5" />
          </button>
        </div>
        <div className="overflow-y-auto space-y-5 p-5">
          <div className="grid sm:grid-cols-2 gap-4">
            <label>
              <span className={labelClass}>{t('access.roleName')}</span>
              <input
                className={inputClass}
                value={name}
                required
                readOnly={!!role}
                maxLength={100}
                onChange={(e) => setName(e.target.value)}
              />
            </label>
            <label>
              <span className={labelClass}>{t('access.description')}</span>
              <input
                className={inputClass}
                value={description}
                onChange={(e) => setDescription(e.target.value)}
              />
            </label>
          </div>
          <fieldset>
            <legend className={labelClass}>{t('users.permissions')}</legend>
            <p className="mb-3 text-sm text-muted">{t('access.scopeHint')}</p>
            {obsolete.length > 0 && (
              <div className={`${alertError} mb-3`}>
                <p>{t('access.obsolete')}</p>
                {obsolete.map((code) => (
                  <label key={code} className="mt-2 flex items-center gap-3">
                    <input
                      type="checkbox"
                      className={checkboxClass}
                      checked
                      onChange={() => setSelected((items) => items.filter((key) => key !== code))}
                    />
                    <code dir="ltr">{code}</code>
                  </label>
                ))}
              </div>
            )}
            <div className="grid sm:grid-cols-2 gap-2">
              {directory.available_permissions.map((code) => {
                const explicit = selected.includes(code);
                const inherited = !explicit && implied.has(code);
                const allowed = directory.grantable_permissions.includes(code);
                return (
                  <label
                    key={code}
                    className={`flex gap-3 items-start p-3 rounded-lg border ${explicit || inherited ? 'border-primary/40 bg-primary/5' : 'border-border'} ${!allowed ? 'opacity-50' : inherited ? '' : 'cursor-pointer hover:border-primary'}`}
                  >
                    <input
                      type="checkbox"
                      className={`${checkboxClass} mt-1`}
                      value={code}
                      checked={explicit || inherited}
                      disabled={!allowed || inherited}
                      onChange={() =>
                        setSelected((items) =>
                          explicit ? items.filter((key) => key !== code) : [...items, code]
                        )
                      }
                    />
                    <span className="text-sm font-medium">
                      {permissionLabel(code, t)}
                      <span className="block text-xs font-normal text-muted mt-1">
                        <code dir="ltr">{code}</code>
                        {inherited && ' · ' + t('access.included')}
                      </span>
                    </span>
                  </label>
                );
              })}
            </div>
          </fieldset>
        </div>
        <div className="border-t border-border p-5 space-y-3">
          {error && (
            <div className={alertError} role="alert">
              {error}
            </div>
          )}
          <div className="flex gap-3 justify-end">
            <button type="button" className={btnSecondary} onClick={onClose} disabled={saving}>
              {t('common.cancel')}
            </button>
            <button
              type="submit"
              disabled={saving || !name.trim() || obsolete.length > 0}
              className={btnPrimary}
            >
              {saving ? t('common.saving') : role ? t('common.saveChanges') : t('common.create')}
            </button>
          </div>
        </div>
      </form>
    </dialog>
  );
}
