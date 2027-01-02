import './accent.js';

type Theme = 'light' | 'dark';
type Preferences = {
  accent_color: string | null;
  theme: Theme | null;
  locale: string | null;
};
type Change = Partial<Preferences>;
const fields = (change: Change) => Object.keys(change) as (keyof Preferences)[];
type Profile = Preferences & { profile_key: string | null };
type Status = 'loading' | 'saving' | 'saved' | 'error' | 'guest';
type Picker = CustomElementConstructor & {
  guestColor: string;
  defaultColor: string;
  display(color: string): void;
  saveGuest(color: string): void;
  showSaveError(failed: boolean): void;
  onPick?: (color: string | null) => void;
  onGuestChange?: () => void;
};
type RequestProfile = (path: string, init: RequestInit) => Promise<Response>;

const path = '/api/auth/session/appearance';
const fallback = '#19bdd0';
const initial = {
  color: fallback,
  status: 'loading' as Status,
  profile: false,
  preferenceError: false,
  theme: null as Theme | null,
  locale: null as string | null,
};
let snapshot = initial;
const listeners = new Set<() => void>();
let retry = () => {};
let edit: ((change: Change) => void) | undefined;

export const accentStore = {
  subscribe(listener: () => void) {
    listeners.add(listener);
    return () => listeners.delete(listener);
  },
  getSnapshot: () => snapshot,
  getServerSnapshot: () => initial,
  retry: () => retry(),
};

// Only explicit selections from signed-in controls are profile edits. Guest
// storage, browser defaults, geo-detection and URL navigation stay local.
function setPreference(change: Change) {
  if (!edit || !snapshot.profile) return false;
  edit(change);
  return true;
}

export const setProfileLocale = (locale: string) => setPreference({ locale });
export const setProfileTheme = (theme: Theme) => setPreference({ theme });

// Local development runs on separate ports. Only a short-lived invalidation
// signal crosses ports. Never put the account key, session or color in a cookie.
const signal = 'mdhaps-appearance-change';
let sent = '';
export function notifyAccentChange() {
  sent = Math.random().toString(36).slice(2);
  try {
    document.cookie =
      signal +
      '=' +
      sent +
      '; Path=/; Max-Age=30; SameSite=Strict' +
      (location.protocol === 'https:' ? '; Secure' : '');
  } catch {
    // A focus or visibility change also revalidates against the profile.
  }
}

async function readProfile(response: Response): Promise<Profile> {
  if (!response.ok) throw new Error('Profile unavailable');
  const result: Profile = await response.json();
  if (
    (result.profile_key !== null && typeof result.profile_key !== 'string') ||
    (result.accent_color !== null && !/^#[0-9a-f]{6}$/i.test(result.accent_color)) ||
    (result.locale !== null && typeof result.locale !== 'string') ||
    (result.theme !== null && result.theme !== 'light' && result.theme !== 'dark')
  ) {
    throw new Error('Invalid appearance response');
  }
  return result;
}

/** One adapter per document. All controls share one profile and one write queue. */
export function connectAccentProfile(request: RequestProfile) {
  const picker = customElements.get('mdhaps-accent') as Picker;
  let disposed = false;
  let server: Profile | undefined;
  let pending: Change = {};
  // An unrelated choice must never silently retry an older failed edit.
  let failed: Change = {};
  let saving = false;
  let revalidate = false;
  let reading: AbortController | undefined;

  function update(status: Status) {
    if (status === 'saved' && fields(failed).length) status = 'error';
    const values = { ...server, ...failed, ...pending };
    const profile = !!server?.profile_key;
    const color =
      values.accent_color ??
      (profile || 'accent_color' in failed || 'accent_color' in pending
        ? picker.defaultColor
        : picker.guestColor);
    picker.display(color);
    picker.showSaveError(status === 'error' && 'accent_color' in failed);
    snapshot = {
      color,
      status,
      profile,
      preferenceError: status === 'error' && ('locale' in failed || 'theme' in failed),
      theme: values.theme ?? null,
      locale: values.locale ?? null,
    };
    listeners.forEach((listener) => listener());
  }

  function guest() {
    if ('accent_color' in pending) picker.saveGuest(pending.accent_color ?? picker.defaultColor);
    pending = {};
    failed = {};
    update('guest');
  }

  async function refresh() {
    if (disposed) return;
    if (saving) {
      revalidate = true;
      return;
    }
    revalidate = false;
    reading?.abort();
    const controller = new AbortController();
    reading = controller;
    try {
      const signal = AbortSignal.any([controller.signal, AbortSignal.timeout(6000)]);
      const profile = await readProfile(await request(path, { signal }));
      if (controller.signal.aborted) return;
      // Never replay the previous account's edits after a login switch.
      if (server && server.profile_key !== profile.profile_key) {
        pending = {};
        failed = {};
      }
      for (const key of fields(failed)) {
        if (profile[key] === failed[key]) delete failed[key];
      }
      server = profile;
      if (!server.profile_key) guest();
      else if (!fields(pending).length) update('saved');
      else void save();
    } catch {
      if (controller.signal.aborted) return;
      if (!server?.profile_key && 'accent_color' in pending) guest();
      else update('error');
    } finally {
      if (reading === controller) reading = undefined;
    }
  }

  // A dropped connection may have lost the request or only its reply. Read
  // back first, then retry at most once under an atomic server precondition.
  // Keep one deadline for the entire operation, including recovery.
  async function persist(before: Profile, sent: Change) {
    const signal = AbortSignal.timeout(15000);
    const patch = (changes: Change, expected?: Change) =>
      request(path, {
        method: 'PATCH',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ ...changes, profile_key: before.profile_key, expected }),
        keepalive: true,
        signal,
      });
    let response: Response;
    try {
      response = await patch(sent);
    } catch (error) {
      if (disposed || signal.aborted || !(error instanceof TypeError)) throw error;
      const current = await readProfile(await request(path, { signal }));
      if (disposed || current.profile_key !== before.profile_key) return null;
      const missing = fields(sent).filter(
        (key) => pending[key] === sent[key] && current[key] !== sent[key]
      );
      if (!missing.length) return current;
      if (missing.some((key) => current[key] !== before[key])) {
        throw new Error('Preferences changed elsewhere');
      }
      const select = (source: Change) =>
        Object.fromEntries(missing.map((key) => [key, source[key]]));
      response = await patch(select(sent), select(current));
    }
    if (response.status === 401 || response.status === 409) return null;
    return readProfile(response);
  }

  // Only send changed fields. An edit on another device must not be reverted
  // just because this tab still has a stale copy of an unrelated preference.
  async function save() {
    if (saving || !server?.profile_key) return;
    reading?.abort();
    saving = true;
    const sent = { ...pending };
    update('saving');
    try {
      const result = await persist(server, sent);
      if (!result) {
        if (disposed) return;
        pending = {};
        failed = {};
        saving = false;
        server = undefined;
        update('loading');
        await refresh();
        return;
      }
      notifyAccentChange();
      if (disposed) return;
      server = result;
      saving = false;
      // A later click may have superseded any subset of this request.
      for (const key of fields(sent)) {
        if (pending[key] === sent[key]) delete pending[key];
      }
      if (fields(pending).length) return void save();
      update('saved');
      if (revalidate) void refresh();
    } catch {
      saving = false;
      if (!disposed) {
        Object.assign(failed, pending);
        pending = {};
        update('error');
        if (revalidate) void refresh();
      }
    }
  }

  edit = (change) => {
    for (const key of fields(change)) delete failed[key];
    Object.assign(pending, change);
    if (server && !server.profile_key) guest();
    else if (server && !saving) void save();
    else {
      update('saving');
      if (!saving && !reading) void refresh();
    }
  };
  picker.onPick = (accent_color) => edit?.({ accent_color });
  picker.onGuestChange = () => {
    if (server && !server.profile_key) guest();
  };
  retry = () => {
    if (fields(failed).length && server?.profile_key) edit?.({ ...failed });
    else void refresh();
  };
  const visible = () => {
    if (!document.hidden) void refresh();
  };
  const changed = (event: CookieChangeEvent) => {
    if (event.changed.some((item) => item.name === signal && item.value !== sent)) void refresh();
  };
  const restored = (event: PageTransitionEvent) => {
    if (event.persisted) void refresh();
  };
  let cookies: CookieStore | undefined;
  try {
    cookies = window.cookieStore;
  } catch {
    // Cookies may be blocked in a sandboxed theme preview.
  }
  cookies?.addEventListener('change', changed);
  document.addEventListener('visibilitychange', visible);
  window.addEventListener('focus', visible);
  window.addEventListener('online', visible);
  window.addEventListener('pageshow', restored);
  update('loading');
  void refresh();

  return () => {
    disposed = true;
    reading?.abort();
    edit = undefined;
    picker.onGuestChange = undefined;
    picker.onPick = undefined;
    retry = () => {};
    server = undefined;
    pending = {};
    failed = {};
    update('loading');
    cookies?.removeEventListener('change', changed);
    document.removeEventListener('visibilitychange', visible);
    window.removeEventListener('focus', visible);
    window.removeEventListener('online', visible);
    window.removeEventListener('pageshow', restored);
  };
}
