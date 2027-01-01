export const formats = {
  wxr: 'WordPress WXR',
  wp_rest: 'WordPress REST API',
  ghost: 'Ghost',
  drupal: 'Drupal',
  joomla: 'Joomla',
  jsonfeed: 'JSON Feed',
  rss: 'RSS',
  atom: 'Atom',
  csv: 'CSV',
  json: 'JSON',
};

export type Format = keyof typeof formats;
export type Source = { data: string; name: string; format: Format | 'auto' };

async function readBytes(file: File, signal?: AbortSignal) {
  signal?.throwIfAborted();
  try {
    return await file.arrayBuffer();
  } catch (error) {
    // Windows WebKit can transiently lose access to a freshly selected file.
    // Retry only the local read, before decoding or contacting the API.
    if (!(error instanceof DOMException) || error.name !== 'NotFoundError')
      throw new Error('file_unavailable');
  }
  await new Promise((resolve) => setTimeout(resolve, 80));
  signal?.throwIfAborted();
  try {
    return await file.arrayBuffer();
  } catch {
    throw new Error('file_unavailable');
  }
}

export async function readExport(
  files: File[],
  format: Source['format'],
  signal?: AbortSignal
): Promise<Source> {
  if (files.length > 1000 || files.reduce((size, file) => size + file.size, 0) > 8 * 1024 * 1024)
    throw new Error('too_large');
  async function decode(file: File) {
    const bytes = await readBytes(file, signal);
    signal?.throwIfAborted();
    try {
      return new TextDecoder('utf-8', { fatal: true }).decode(bytes);
    } catch {
      throw new Error('invalid_export');
    }
  }
  if (files.length === 1) return { name: files[0].name, format, data: await decode(files[0]) };
  const numbers = files.map((file) => /^part-(\d{1,9})\.json$/i.exec(file.name)?.[1]);
  if (
    !['auto', 'wp_rest'].includes(format) ||
    numbers.includes(undefined) ||
    new Set(numbers.map(Number)).size !== files.length
  )
    throw new Error('invalid_batch');
  const parts = [...files].sort((a, b) => a.name.localeCompare(b.name, 'en', { numeric: true }));
  const arrays: string[] = [];
  let count = 0;
  for (const file of parts) {
    const source = (await decode(file)).trim();
    let rows: unknown;
    try {
      rows = JSON.parse(source);
    } catch {
      throw new Error('invalid_batch');
    }
    if (
      !Array.isArray(rows) ||
      !rows.length ||
      !rows.every(
        (row) =>
          row &&
          ['post', 'page'].includes(row.type) &&
          row.title &&
          typeof row.title === 'object' &&
          row.content &&
          typeof row.content === 'object'
      )
    )
      throw new Error('invalid_batch');
    count += rows.length;
    if (count > 1000) throw new Error('too_many');
    // Keep the original JSON tokens for the API's strict duplicate-key validation.
    arrays.push(source.slice(1, -1));
  }
  return {
    format: 'wp_rest',
    name: parts[0].name + ' … ' + parts[parts.length - 1].name,
    data: '[' + arrays.join(',') + ']',
  };
}

export type Issue = 'reserved' | 'duplicate' | 'skipped' | 'invalid' | 'schema' | 'imported';
export type Item = {
  index: number;
  type?: string;
  fields?: { title: string; body: string; excerpt?: string };
  slug?: string;
  issue?: Issue;
  errors?: { field: string }[];
  source_url?: string;
  target_url?: string | null;
  source_status?: string;
  proposed_slug?: string;
  warnings?: string[];
  media?: string[];
};
export type Created = Pick<Item, 'index' | 'source_url' | 'target_url' | 'warnings'> & {
  type: string;
  id: string;
  slug: string;
};
export type WordPressCounts = Partial<
  Record<'posts' | 'pages', { total: number; included: number; skipped: number; remaining: number }>
>;
export type Plan = { format: Format; theme: string; items: Item[]; wp_counts?: WordPressCounts };
export type Selection = { index: number; slug: string };
export type Review = { plan: Plan; slugs: Record<number, string>; picked: Set<number> };
export const batchSize = 50;
export const editable = (row: Item) =>
  !row.issue || row.issue === 'duplicate' || row.issue === 'reserved';

export function review(plan: Plan, previous?: Review): Review {
  const picked = new Set<number>();
  const slugs: Record<number, string> = {};
  for (const item of plan.items) {
    const { index } = item;
    if (previous ? previous.picked.has(index) && editable(item) : !item.issue) picked.add(index);
    // The server only receives selected addresses. Keep other pending edits on refresh.
    slugs[index] =
      previous && !previous.picked.has(index) && editable(item)
        ? (previous.slugs[index] ?? item.slug ?? '')
        : (item.slug ?? '');
  }
  return { plan, picked, slugs };
}

function destination(row: Item, slug: string) {
  if (!row.target_url || row.slug === slug) return row.target_url;
  return row.target_url.slice(0, row.target_url.lastIndexOf('/') + 1) + slug;
}

export function inspect({ plan, picked, slugs }: Review) {
  const used = new Map<string, number>();
  const addresses = new Set<string>();
  for (const row of plan.items) {
    const key = row.type + '/' + slugs[row.index];
    if (row.issue !== 'imported' && !editable(row)) continue;
    addresses.add(key);
    if (picked.has(row.index) || row.issue === 'imported') used.set(key, (used.get(key) ?? 0) + 1);
  }
  return plan.items.map((item) => {
    const slug = slugs[item.index];
    const selected = picked.has(item.index);
    const invalid =
      editable(item) && (!/^[a-z0-9](?:[a-z0-9-]*[a-z0-9])?$/.test(slug) || slug.length > 255);
    const conflict =
      editable(item) &&
      ((item.issue && item.slug === slug) ||
        (used.get(item.type + '/' + slug) ?? 0) > Number(selected));
    const proposed = item.proposed_slug;
    const suggestion =
      conflict && proposed && !addresses.has(item.type + '/' + proposed) ? proposed : undefined;
    if (suggestion) addresses.add(item.type + '/' + suggestion);
    const status: Issue | 'ready' = invalid
      ? 'invalid'
      : conflict
        ? item.issue === 'reserved' && item.slug === slug
          ? 'reserved'
          : 'duplicate'
        : editable(item)
          ? 'ready'
          : item.issue!;
    return {
      item,
      slug,
      selected,
      status,
      invalid,
      suggestion,
      url: destination(item, slug),
    } as const;
  });
}

export type Entry = ReturnType<typeof inspect>[number];
export function importPlan(rows: Entry[]): Selection[] {
  return rows
    .filter((row) => row.selected || row.status === 'imported')
    .map(({ item, slug }) => ({ index: item.index, slug }));
}

// A quoted CSV cell can still be interpreted as a formula by spreadsheet software.
function csvCell(raw: string | number | string[] | null | undefined) {
  const text = (Array.isArray(raw) ? raw.join(' | ') : String(raw ?? ''))
    .replace(/[\t\r\n]/g, ' ')
    .trim();
  const safe = /^[=+@\-＝＋－＠]/u.test(text) ? "'" + text : text;
  return '"' + safe.replaceAll('"', '""') + '"';
}

export function report(
  rows: Entry[],
  saved: Created[],
  media: Record<string, string>,
  format: 'csv' | 'json'
) {
  const created = new Map(saved.map((draft) => [draft.index, draft]));
  const items = rows.map(({ item, status, slug, selected, url }) => {
    const draft = created.get(item.index);
    return {
      index: item.index,
      type: item.type ?? '',
      title: item.fields?.title ?? '',
      source_status: item.source_status ?? '',
      source_url: draft?.source_url ?? item.source_url ?? '',
      target_url: (draft ? draft.target_url : url) ?? '',
      slug: draft?.slug ?? slug,
      status: draft ? 'created' : status === 'ready' && !selected ? 'not_selected' : status,
      warnings: draft?.warnings ?? item.warnings ?? [],
      media: item.media ?? [],
      uploads: (item.media ?? []).map((src) => media[src] ?? ''),
    };
  });
  if (format === 'json') return JSON.stringify(items, null, 2);
  return (
    '\uFEFF' +
    [Object.keys(items[0] ?? {}), ...items.map(Object.values)]
      .map((line) => line.map(csvCell).join(','))
      .join('\r\n')
  );
}
