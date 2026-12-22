// Share invalidations only. Other tabs always fetch their own authorized data.
const channel = 'mdhaps.translation-change';
const pendingKey = 'mdhaps.changed-source';
let pending: { id: string; at: number } | undefined;

export function announceTranslationChange() {
  window.dispatchEvent(new Event(channel));
  try {
    localStorage.setItem(channel, String(Date.now()));
  } catch {
    // Focus and polling still work without browser storage.
  }
}

export function announceSourceChange(id: string) {
  pending = { id, at: Date.now() };
  try {
    sessionStorage.setItem(pendingKey, JSON.stringify(pending));
  } catch {
    // Same-document navigation can use the in-memory copy.
  }
  announceTranslationChange();
}

// Show the message once, in the tab returning from the edit form.
export function takeChangedSource() {
  let item = pending;
  pending = undefined;
  try {
    const saved = sessionStorage.getItem(pendingKey);
    sessionStorage.removeItem(pendingKey);
    if (!item && saved) item = JSON.parse(saved);
  } catch {
    // No persisted message.
  }
  if (item && typeof item.id === 'string' && Date.now() - item.at < 60_000) return item.id;
  return undefined;
}

export function subscribeToTranslations(refresh: () => void) {
  const active = () => {
    if (!document.hidden) refresh();
  };
  const otherTab = (e: StorageEvent) => {
    if (e.key === channel) active();
  };
  window.addEventListener('storage', otherTab);
  window.addEventListener(channel, active);
  window.addEventListener('focus', active);
  document.addEventListener('visibilitychange', active);
  const timer = window.setInterval(active, 12_000);
  return () => {
    window.removeEventListener('storage', otherTab);
    window.removeEventListener(channel, active);
    window.removeEventListener('focus', active);
    document.removeEventListener('visibilitychange', active);
    window.clearInterval(timer);
  };
}
