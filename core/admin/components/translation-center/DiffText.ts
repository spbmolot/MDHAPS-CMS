export function fieldText(value: unknown) {
  if (value == null) return '';
  return typeof value === 'string'
    ? value
    : JSON.stringify(value, (key, item) => (key === '_block_id' ? undefined : item));
}

export function plainText(value: string) {
  // Render as React text, never as HTML. Keep visible word boundaries in rich text.
  return value
    .replace(/<\/?[a-zA-Z][^<>]*>/g, ' ')
    .replace(/\s+/g, ' ')
    .trim();
}

// Diff by token rather than character, so 12 → 16 marks both full numbers.
// The common edges take linear time even for long articles and reordered lists.
function tokens(value: string) {
  return value.match(/\p{N}+(?:[.,]\p{N}+)*|[\p{L}\p{M}]+|\s+|./gu) ?? [];
}

export function highlightChange(oldValue: unknown, newValue: unknown) {
  const a = fieldText(oldValue);
  const b = fieldText(newValue);
  const oldText = plainText(a);
  const newText = plainText(b);
  // For changed link destinations, formatting or whitespace show the raw change.
  const before = tokens(oldText === newText ? a : oldText);
  const after = tokens(oldText === newText ? b : newText);
  const limit = Math.min(before.length, after.length);
  let left = 0;
  while (left < limit && before[left] === after[left]) left++;
  let right = 0;
  while (right < limit - left && before.at(-1 - right) === after.at(-1 - right)) right++;
  return {
    prefix: before.slice(0, left).join(''),
    suffix: before.slice(before.length - right).join(''),
    removed: before.slice(left, before.length - right).join(''),
    added: after.slice(left, after.length - right).join(''),
  };
}
