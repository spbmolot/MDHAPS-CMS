type Block = { type?: unknown; blocks?: unknown; _design?: unknown };

function isBlock(value: unknown): value is Block {
  return (
    !!value &&
    typeof value === 'object' &&
    !Array.isArray(value) &&
    'type' in value &&
    typeof value.type === 'string'
  );
}

// The translated list owns its order and content. Copy only matching layout
// data, never missing children or media from another section at this position.
export function translatedBlocks(
  source: unknown,
  translation: unknown[],
  studio: boolean,
  depth = 0
): unknown[] {
  if (!Array.isArray(source)) return translation;
  return translation.map((row, index) => {
    const original: unknown = source[index];
    if (!isBlock(row) || !isBlock(original) || original.type !== row.type) return row;
    // Studio shares the source design. Default keeps its legacy flat semantics
    // and its own explicit overrides when the editor localized a layout.
    const result = { ...row };
    if (
      (studio || ((depth > 0 || row.type === 'container') && !('_design' in row))) &&
      '_design' in original
    ) {
      result._design = original._design;
    }
    if (depth < 2 && row.type === 'container' && Array.isArray(row.blocks))
      result.blocks = translatedBlocks(original.blocks, row.blocks, studio, depth + 1);
    return result;
  });
}
