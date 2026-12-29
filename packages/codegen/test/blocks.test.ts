import ts from 'typescript';
import { describe, expect, it } from 'vitest';

import { fieldTsType, generateDts, type FieldDefinition } from '../src/generate.js';

const title: FieldDefinition = { name: 'title', type: 'text', required: true };
it('preserves primitive arrays and literal choices', () => {
  const field = { name: 'colors', type: 'array' };
  expect(fieldTsType({ ...field, item: { type: 'select', options: ['blue', 'red'] } })).toBe(
    '("blue" | "red")[]'
  );
  expect(fieldTsType({ ...field, item: { type: 'number' } })).toBe('number[]');
  expect(fieldTsType({ ...field, item: { type: 'boolean' } })).toBe('boolean[]');
});
const link: FieldDefinition = {
  name: 'link',
  type: 'object',
  required: true,
  children: [
    { name: 'label', type: 'text', required: true },
    { name: 'open-in', type: 'select', options: ['tab', 'window'] },
  ],
};
const sections: FieldDefinition = {
  name: 'sections',
  type: 'blocks',
  required: true,
  maxItems: 8,
  block_types: [
    { name: 'hero', label: 'Heading */ hero', children: [title, link] },
    {
      name: 'card_grid',
      label: 'Grid',
      children: [
        {
          name: 'cards',
          type: 'array',
          item: { type: 'object', children: [link, { name: 'featured', type: 'boolean' }] },
        },
      ],
    },
  ],
};
const page = { id: '1', name: 'page', fields: [sections] };

/** Type-check the output and its consumer in memory, including @ts-expect-error. */
function typeCheck(source: string) {
  const options: ts.CompilerOptions = {
    target: ts.ScriptTarget.ES2022,
    lib: ['lib.es2022.d.ts'],
    strict: true,
    types: [],
    noEmit: true,
    skipLibCheck: true,
  };
  const name = 'blocks-consumer.ts';
  const host = ts.createCompilerHost(options);
  const read = host.readFile;
  host.readFile = (file) => (file.endsWith(name) ? source : read(file));
  const program = ts.createProgram([name], options, host);
  return ts
    .getPreEmitDiagnostics(program)
    .map((d) => ts.flattenDiagnosticMessageText(d.messageText, '\n'));
}

describe('composite fields', () => {
  it('supports standalone inline shapes and typed, importable nested interfaces', () => {
    expect(fieldTsType(sections)).toContain('_block_id?: string');
    expect(fieldTsType(link)).toBe('{ label: string; "open-in"?: "tab" | "window" }');
    const out = generateDts([page]);
    expect(out).toContain('sections: (PageSectionsBlockHero | PageSectionsBlockCardGrid)[];');
    expect(out).toContain('cards?: PageSectionsBlockCardGridCardsItem[];');
    expect(out).toContain('link: PageSectionsBlockCardGridCardsItemLink;');
    expect(out).toContain('export interface PageSectionsBlockHeroLink {');
    expect(out).toContain('type: "card_grid";');
  });

  it('narrows the union by type and checks nested required properties and selects', () => {
    const out = generateDts([page]);
    expect(
      typeCheck(
        out +
          `
      declare const page: TypedContent<'page'>;
      for (const section of page.fields.sections) {
        const id: string | undefined = section._block_id;
        // @ts-expect-error ids must be strings
        section._block_id = 23;
        section._design = { padX: 18, tablet: { columns: 2 }, mobile: { hidden: false } };
        // @ts-expect-error breakpoints cannot be nested
        section._design = { tablet: { mobile: { padX: 0 } } };
        if (section.type === 'hero') {
          const title: string = section.title;
          const mode: 'tab' | 'window' | undefined = section.link['open-in'];
          // @ts-expect-error only the card grid has cards
          section.cards;
        } else {
          const label: string | undefined = section.cards?.[0].link.label;
          // @ts-expect-error cards require a link
          section.cards = [{ featured: true }];
        }
      }
      // @ts-expect-error unknown block
      page.fields.sections.push({ type: 'video' });
      // @ts-expect-error wrong option in a nested field
      const invalid: PageSectionsBlockHeroLink = {label: 'View', 'open-in': 'modal'};
    `
      )
    ).toEqual([]);
  });

  it('reserves root interface names and deduplicates colliding nested identifiers', () => {
    const out = generateDts([
      {
        ...page,
        fields: [
          { ...link, name: 'fields' },
          { ...link, name: 'hero_link' },
          { ...link, name: 'hero-link' },
          { ...link, name: 'blog_fields' },
        ],
      },
      { id: '2', name: 'page_blog', fields: [title] },
    ]);
    expect(out).toContain('fields: PageFields2;');
    expect(out).toContain('hero_link: PageHeroLink;');
    expect(out).toContain('"hero-link": PageHeroLink2;');
    expect(out).toContain('blog_fields: PageBlogFields2;');
    expect(out).toContain('page_blog: PageBlogFields;');
  });

  it('applies index signatures to every child while keeping block tags literal', () => {
    const out = generateDts([page], { indexSignature: true });
    expect(out.match(/\[key: string\]: unknown;/g)).toHaveLength(7); // six interfaces plus meta
    expect(out).toContain('type: "hero";');
  });
});
