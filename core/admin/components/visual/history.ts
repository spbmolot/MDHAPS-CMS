import { isObject, type FieldValues } from '../../lib/fieldValues';

export type DocumentState = { title: string; body: string; blocks: FieldValues[] };
export type Snapshot = {
  page: DocumentState;
  active: number;
  scope?: number[];
  label: string;
  group?: string;
  time: number;
};
export type Timeline = { items: Snapshot[]; cursor: number };

export function readPage(fields: FieldValues): DocumentState {
  return {
    title: typeof fields.title === 'string' ? fields.title : '',
    body: typeof fields.body === 'string' ? fields.body : '',
    blocks: Array.isArray(fields.blocks) ? fields.blocks.filter(isObject) : [],
  };
}

export function initial(page: DocumentState, label: string): Timeline {
  return { items: [{ page, active: page.blocks.length ? 0 : -1, label, time: 0 }], cursor: 0 };
}

// Retain the opening state. New edits after an undo discard the redo branch.
// Adjacent keystrokes and slider ticks on one property form a single undo step.
export function record(timeline: Timeline, next: Snapshot): Timeline {
  const { items, cursor } = timeline;
  const current = items[cursor];
  const merge =
    next.group &&
    next.group === current.group &&
    cursor === items.length - 1 &&
    next.time - current.time < 850;
  const steps = items.slice(0, cursor + (merge ? 0 : 1));
  steps.push(next);
  if (steps.length > 81) steps.splice(1, 1);
  return { items: steps, cursor: steps.length - 1 };
}

export function jump(timeline: Timeline, cursor: number): Timeline {
  if (cursor < 0 || cursor >= timeline.items.length || cursor === timeline.cursor) return timeline;
  return {
    items: timeline.items.map((item, i) => (i === cursor ? { ...item, group: undefined } : item)),
    cursor,
  };
}

export function moveBlock(blocks: FieldValues[], from: number, to: number) {
  if (from === to || !blocks[from] || !blocks[to]) return blocks;
  const next = blocks.slice();
  next.splice(to, 0, ...next.splice(from, 1));
  return next;
}
