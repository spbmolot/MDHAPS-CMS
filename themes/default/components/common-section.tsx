import type { ReactNode } from 'react';
import { designProps } from '../../../packages/visual/design';
import styles from './common-section.module.css';

const types = ['stats', 'faq', 'steps', 'pricing', 'quote'] as const;
export function isCommonSection(type: unknown): type is (typeof types)[number] {
  return types.some((kind) => kind === type);
}

type Props = {
  block: { type?: unknown; title?: unknown; text?: unknown; items?: unknown; _design?: unknown };
  studio?: boolean;
  uploadBase?: string;
  edit?: (name: string, index?: number) => ReactNode;
};

const text = (value: unknown) => (typeof value === 'string' ? value : '');

// Both themes and the canvas use this markup. Only the editing canvas supplies
// inline fields. Keep original indices, including in incomplete draft rows.
export function CommonSection({ block, studio, uploadBase, edit }: Props) {
  const kind = block.type;
  if (!isCommonSection(kind)) return null;
  const title = edit ? edit('title') : text(block.title);
  const entries: unknown[] = Array.isArray(block.items) ? block.items : [];
  const items = entries.map((row, index) => {
    if (!row || typeof row !== 'object' || Array.isArray(row)) return null;
    const field = (name: string) =>
      edit ? edit(name, index) : text((row as Record<string, unknown>)[name]);
    const name = field('title');
    const detail = field('text');

    if (kind === 'faq') {
      // Contenteditable fields in a summary would also toggle the disclosure.
      // Expand the answers for editing, then restore native controls in preview.
      return edit ? (
        <div key={index} className={styles.question}>
          <h3>{name}</h3>
          <p>{detail}</p>
        </div>
      ) : (
        <details key={index} className={styles.question}>
          <summary>
            <h3>{name}</h3>
          </summary>
          <p>{detail}</p>
        </details>
      );
    }
    if (kind === 'stats') {
      return (
        <div key={index} className={styles.metric}>
          <dt>{detail}</dt>
          <dd>{name}</dd>
        </div>
      );
    }
    return (
      <li key={index} className={kind === 'steps' ? styles.step : styles.plan}>
        {kind === 'steps' && <span aria-hidden="true">{String(index + 1).padStart(2, '0')}</span>}
        <h3>{name}</h3>
        {kind === 'pricing' && <p className={styles.price}>{field('price')}</p>}
        <p>{detail}</p>
      </li>
    );
  });

  return (
    <section
      className={styles.section + (studio ? ' ' + styles.studio : '')}
      data-block={kind}
      data-visual-block=""
      {...designProps(block._design, uploadBase)}
    >
      {kind === 'quote' ? (
        <figure className={styles.quote}>
          <blockquote>
            <p>{edit ? edit('text') : text(block.text)}</p>
          </blockquote>
          <figcaption>{title}</figcaption>
        </figure>
      ) : (
        <>
          <h2 className={studio ? undefined : 'section-title text-balance'}>{title}</h2>
          {kind === 'faq' ? (
            <div className={styles.questions}>{items}</div>
          ) : kind === 'stats' ? (
            <dl className={styles.grid} data-visual-grid="">
              {items}
            </dl>
          ) : kind === 'steps' ? (
            <ol className={styles.grid} data-visual-grid="">
              {items}
            </ol>
          ) : (
            <ul className={styles.grid} data-visual-grid="">
              {items}
            </ul>
          )}
        </>
      )}
    </section>
  );
}
