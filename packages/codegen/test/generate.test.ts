import { describe, it, expect } from 'vitest';

import {
  generateDts,
  toPascalCase,
  propertyKey,
  fieldTsType,
  type ContentTypeResponse,
} from '../src/generate.js';

const fixture: ContentTypeResponse[] = [
  {
    id: '1',
    name: 'post',
    label: 'Post',
    description: 'Blog posts',
    fields: [
      { name: 'title', type: 'text', label: 'Title', required: true },
      { name: 'body', type: 'richtext', label: 'Body', required: false, help_text: 'HTML content' },
      { name: 'featured_image', type: 'image', label: 'Featured image', required: false },
      { name: 'views', type: 'number', label: 'Views', required: false },
      { name: 'is_featured', type: 'boolean', label: 'Featured?', required: false },
      { name: 'published_on', type: 'date', label: 'Publish date', required: false },
      {
        name: 'category',
        type: 'select',
        label: 'Category',
        required: false,
        options: ['news', 'tech', "it's"],
      },
      { name: 'mood', type: 'select', label: 'Mood', required: false, options: null },
      {
        name: 'related',
        type: 'relation',
        label: 'Related post',
        required: false,
        relation_type: 'post',
      },
    ],
  },
  {
    id: '2',
    name: 'landing_page',
    label: 'Landing page',
    fields: [
      { name: 'hero-title', type: 'text', label: 'Hero title', required: true },
      { name: 'seo noindex', type: 'boolean', label: 'Noindex', required: false },
    ],
  },
  {
    id: '3',
    name: 'banner',
    label: 'Banner',
    source: 'promo-plugin',
    fields: [{ name: 'cta', type: 'text', label: 'CTA', required: false, source: 'promo-plugin' }],
  },
];

describe('toPascalCase', () => {
  it('converts snake_case and kebab-case', () => {
    expect(toPascalCase('post')).toBe('Post');
    expect(toPascalCase('landing_page')).toBe('LandingPage');
    expect(toPascalCase('landing-page')).toBe('LandingPage');
  });
  it('handles leading digits and empty input', () => {
    expect(toPascalCase('123abc')).toBe('Type123abc');
    expect(toPascalCase('---')).toBe('Type');
  });
});

describe('propertyKey', () => {
  it('keeps valid identifiers bare, quotes the rest', () => {
    expect(propertyKey('featured_image')).toBe('featured_image');
    expect(propertyKey('hero-title')).toBe('"hero-title"');
    expect(propertyKey('seo noindex')).toBe('"seo noindex"');
  });
});

describe('fieldTsType', () => {
  it('maps scalar types', () => {
    expect(fieldTsType({ name: 'x', type: 'text' })).toBe('string');
    expect(fieldTsType({ name: 'x', type: 'richtext' })).toBe('string');
    expect(fieldTsType({ name: 'x', type: 'image' })).toBe('string');
    expect(fieldTsType({ name: 'x', type: 'relation' })).toBe('string');
    expect(fieldTsType({ name: 'x', type: 'date' })).toBe('string');
    expect(fieldTsType({ name: 'x', type: 'datetime' })).toBe('string');
    expect(fieldTsType({ name: 'x', type: 'number' })).toBe('number');
    expect(fieldTsType({ name: 'x', type: 'boolean' })).toBe('boolean');
    expect(fieldTsType({ name: 'x', type: 'custom-plugin-type' })).toBe('unknown');
  });
  it('select with options becomes a literal union', () => {
    expect(fieldTsType({ name: 'x', type: 'select', options: ['a', 'b'] })).toBe('"a" | "b"');
  });
  it('select without options falls back to string', () => {
    expect(fieldTsType({ name: 'x', type: 'select', options: null })).toBe('string');
    expect(fieldTsType({ name: 'x', type: 'select' })).toBe('string');
  });
});

describe('generateDts', () => {
  it('matches the snapshot for the fixture', () => {
    expect(generateDts(fixture, { apiUrl: 'http://localhost:8020' })).toMatchSnapshot();
  });

  it('generates PascalCase interface names and a ContentTypeMap', () => {
    const out = generateDts(fixture);
    expect(out).toContain('export interface PostFields {');
    expect(out).toContain('export interface LandingPageFields {');
    expect(out).toContain('  post: PostFields;');
    expect(out).toContain('  landing_page: LandingPageFields;');
    expect(out).toContain('export type TypedContent<K extends ContentTypeName>');
  });

  it('marks non-required fields optional and required ones not', () => {
    const out = generateDts(fixture);
    expect(out).toContain('  title: string;');
    expect(out).toContain('  body?: string;');
    expect(out).toContain('  featured_image?: string;');
    expect(out).toContain('  views?: number;');
    expect(out).toContain('  is_featured?: boolean;');
  });

  it('generates select literal unions and string fallback', () => {
    const out = generateDts(fixture);
    expect(out).toContain('category?: "news" | "tech" | "it\'s";');
    expect(out).toContain('mood?: string;');
  });

  it('quotes invalid identifier keys and keeps valid ones bare', () => {
    const out = generateDts(fixture);
    expect(out).toContain('  "hero-title": string;');
    expect(out).toContain('  "seo noindex"?: boolean;');
  });

  it('emits JSDoc from label and help_text', () => {
    const out = generateDts(fixture);
    expect(out).toContain(' * Body');
    expect(out).toContain(' * HTML content');
  });

  it('notes plugin sources in JSDoc', () => {
    const out = generateDts(fixture);
    expect(out).toContain('Provided by plugin: promo-plugin');
    expect(out).toContain('Added by plugin: promo-plugin');
  });

  it('has no index signature by default and adds one with the flag', () => {
    const strict = generateDts(fixture);
    expect(strict).not.toContain('[key: string]: unknown;\n  /**\n   * Title');
    const withIndex = generateDts(fixture, { indexSignature: true });
    expect(withIndex).toContain('export interface PostFields {\n  // Unknown keys are preserved');
    expect(withIndex).toContain('  [key: string]: unknown;\n');
  });

  it('dedupes colliding interface names', () => {
    const out = generateDts([
      { id: '1', name: 'landing_page', fields: [] },
      { id: '2', name: 'landing-page', fields: [] },
    ]);
    expect(out).toContain('LandingPageFields');
    expect(out).toContain('LandingPageFields2');
  });
});
