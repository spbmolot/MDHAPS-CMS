import type { ReactNode } from 'react';
import { cellProps, layoutProps } from '../../../packages/visual/design';

type ContainerProps = {
  block: { _design?: unknown; blocks?: unknown };
  uploadBase?: string;
  editing?: boolean;
  empty?: ReactNode;
  render: (child: Record<string, unknown>, index: number) => ReactNode;
};

// Share the actual grid between the two public themes and the canvas.
// Preserve source indices: editing, drag and drop, and errors use these paths.
export function ContainerSection({
  block,
  uploadBase,
  editing = false,
  empty,
  render,
}: ContainerProps) {
  const children: unknown[] = Array.isArray(block.blocks) ? block.blocks : [];
  return (
    <section data-block="container" {...layoutProps(block._design, uploadBase)}>
      <div data-visual-layout="">
        {!children.length && empty}
        {children.map((item, index) => {
          if (!item || typeof item !== 'object' || Array.isArray(item)) return null;
          const child = item as Record<string, unknown>;
          const content = render(child, index);
          if (content == null) return null;
          return (
            <div
              key={typeof child._block_id === 'string' ? child._block_id : index}
              data-visual-cell=""
              {...cellProps(child._design, editing)}
            >
              {content}
            </div>
          );
        })}
      </div>
    </section>
  );
}
