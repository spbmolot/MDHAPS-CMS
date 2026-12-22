export const periods = [1, 7, 30, 90];
export const tabs = ['overview', 'insights', 'weekly'] as const;
export const maxWeek = 11;
export type Tab = (typeof tabs)[number];

/** Only these options can be carried through sign-in and browser history. */
export function analyticsView(query: Pick<URLSearchParams, 'get'>) {
  const tab = tabs.find((value) => value === query.get('tab')) ?? 'overview';
  const days = periods.find((value) => String(value) === query.get('days')) ?? 7;
  const offset = Number(query.get('weeks_ago'));
  const week = Number.isInteger(offset) && offset >= 0 && offset <= maxWeek ? offset : 0;
  return { tab, days, week };
}

export function analyticsQuery({ tab, days, week }: ReturnType<typeof analyticsView>) {
  const query = new URLSearchParams();
  if (tab !== 'overview') query.set('tab', tab);
  if (tab === 'weekly') query.set('weeks_ago', String(week));
  else if (days !== 7) query.set('days', String(days));
  return query.toString();
}
