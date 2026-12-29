// The same rules apply to the editor preview and both public themes.
// A block owns its copy and position. Only presentation can be inherited.
type Block = Record<string, unknown> & { type: string };

function isBlock(value: unknown): value is Block {
  return (
    !!value &&
    typeof value === 'object' &&
    !Array.isArray(value) &&
    'type' in value &&
    typeof value.type === 'string'
  );
}

function idOf(block: Block) {
  const id = block._block_id;
  return typeof id === 'string' && /^[0-9a-f]{32}$/.test(id) ? id : undefined;
}

export function indexBlocks(roots: readonly unknown[]): Map<string, Record<string, unknown>> {
  const blocks = new Map<string, Block>();
  const duplicates = new Set<string>();
  function visit(rows: readonly unknown[]) {
    for (const row of rows) {
      if (!isBlock(row)) continue;
      const id = idOf(row);
      if (id) {
        if (blocks.has(id)) duplicates.add(id);
        else blocks.set(id, row);
      }
      if (Array.isArray(row.blocks)) visit(row.blocks);
    }
  }
  visit(roots);
  for (const id of duplicates) blocks.delete(id);
  return blocks;
}

// Field order, technical ids and presentation are irrelevant for legacy matches.
function signature(block: Block): string {
  return JSON.stringify(block, (_, value: unknown) => {
    if (!value || typeof value !== 'object' || Array.isArray(value)) return value;
    return Object.fromEntries(
      Object.entries(value)
        .filter(([key]) => !isBlock(value) || (key !== '_design' && key !== '_block_id'))
        .sort(([a], [b]) => (a < b ? -1 : a > b ? 1 : 0))
    );
  });
}

function unique(rows: ReadonlyMap<number, Block>, key: (block: Block) => string) {
  const positions = new Map<string, number | undefined>();
  for (const [i, row] of rows) {
    const value = key(row);
    positions.set(value, positions.has(value) ? undefined : i);
  }
  return positions;
}

/** Source position for each translated sibling. Never infer identity from position. */
export function matchBlocks(
  source: readonly unknown[],
  translation: readonly unknown[],
  reserved: ReadonlySet<string> = new Set()
): (number | undefined)[] {
  const originals = new Map<number, Block>();
  const copies = new Map<number, Block>();
  const byId = new Map<string, number | undefined>();
  const used = new Set(reserved);
  const result = Array<number | undefined>(translation.length).fill(undefined);
  source.forEach((row, i) => {
    if (!isBlock(row)) return;
    const id = idOf(row);
    if (id) byId.set(id, byId.has(id) ? undefined : i);
    if (id || !('_block_id' in row)) originals.set(i, row);
  });
  translation.forEach((row, i) => {
    if (!isBlock(row)) return;
    if (!('_block_id' in row)) {
      copies.set(i, row);
      return;
    }
    const id = idOf(row);
    if (!id) return;
    used.add(id);
    const pos = byId.get(id);
    if (pos !== undefined && originals.get(pos)?.type === row.type) result[i] = pos;
  });
  if (!copies.size) return result;
  for (const [i, row] of originals) {
    const id = idOf(row);
    if (id && (used.has(id) || byId.get(id) === undefined)) originals.delete(i);
  }
  for (const key of [signature, (row: Block) => row.type]) {
    const before = unique(originals, key);
    for (const [value, i] of unique(copies, key)) {
      const pos = before.get(value);
      if (pos === undefined || i === undefined) continue;
      result[i] = pos;
      originals.delete(pos);
      copies.delete(i);
    }
  }
  return result;
}

export function translatedBlocks(
  source: unknown,
  translation: unknown[],
  studio: boolean
): unknown[] {
  if (!Array.isArray(source)) return translation;
  // Explicit ids survive moving a child between containers. Legacy matches
  // never leave their parent, even if another container looks identical.
  const originals = indexBlocks(source);
  const copies = indexBlocks(translation);
  const reserved = new Set(copies.keys());
  function overlay(rows: unknown[], localized: unknown[], depth: number): unknown[] {
    const positions = matchBlocks(rows, localized, reserved);
    return localized.map((item, i) => {
      if (!isBlock(item)) return item;
      const id = idOf(item);
      const pos = positions[i];
      const candidate: unknown = id
        ? copies.has(id) && originals.get(id)
        : pos === undefined
          ? undefined
          : rows[pos];
      const original = isBlock(candidate) && candidate.type === item.type ? candidate : undefined;
      const result = { ...item };
      // Default keeps explicit local styles and the old flat layout for unlinked
      // legacy pages. Studio shares the design of a linked source section.
      const inherit =
        studio || (!('_design' in item) && (id || depth > 0 || item.type === 'container'));
      if (inherit && original && '_design' in original) result._design = original._design;
      if (item.type === 'container' && Array.isArray(item.blocks)) {
        result.blocks = overlay(
          Array.isArray(original?.blocks) ? original.blocks : [],
          item.blocks,
          depth + 1
        );
      }
      return result;
    });
  }
  return overlay(source, translation, 0);
}
