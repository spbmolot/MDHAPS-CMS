/**
 * Pure type-generation logic: turns the GET /api/content-types response
 * into a TypeScript declaration file. No I/O here so it stays fully testable.
 */

export interface FieldDefinition {
  name: string;
  type: string;
  label?: string;
  required?: boolean;
  default?: unknown;
  options?: string[] | null;
  relation_type?: string | null;
  placeholder?: string | null;
  help_text?: string | null;
  source?: string | null;
  children?: FieldDefinition[] | null;
  item?: {
    type?: string;
    children?: FieldDefinition[] | null;
    options?: string[] | null;
    relation_type?: string | null;
  } | null;
  block_types?: BlockDefinition[] | null;
  maxItems?: number | null;
}

export interface BlockDefinition {
  name: string;
  label: string;
  children: FieldDefinition[];
}

export interface ContentTypeResponse {
  id: string;
  name: string;
  label?: string;
  description?: string | null;
  icon?: string | null;
  fields?: FieldDefinition[];
  created_at?: string;
  updated_at?: string;
  source?: string | null;
}

export interface GenerateOptions {
  /** Add `[key: string]: unknown` to every generated fields interface */
  indexSignature?: boolean;
  /** Value for the X-API-Key source note is never embedded; only the API URL */
  apiUrl?: string;
}

const TS_IDENTIFIER = /^[A-Za-z_$][A-Za-z0-9_$]*$/;

/** "landing_page" / "landing-page" -> "LandingPage"; falls back to "Type" if empty */
export function toPascalCase(name: string): string {
  const parts = name.split(/[^A-Za-z0-9]+/).filter(Boolean);
  const result = parts.map((part) => part.charAt(0).toUpperCase() + part.slice(1)).join('');
  if (!result) return 'Type';
  // Identifiers cannot start with a digit
  return /^[0-9]/.test(result) ? `Type${result}` : result;
}

/**
 * Field keys keep their original machine name — themes read them back by those
 * exact keys (`fields.featured_image`). Valid TS identifiers stay bare,
 * everything else (dashes, spaces, leading digits) is emitted quoted.
 */
export function propertyKey(name: string): string {
  return TS_IDENTIFIER.test(name) ? name : JSON.stringify(name);
}

function escapeStringLiteral(value: string): string {
  return JSON.stringify(value);
}

type NestedDeclaration = (
  suffix: string,
  fields: FieldDefinition[],
  block?: BlockDefinition
) => string;

/** Standalone fieldTsType callers get an inline shape. The file generator
 * supplies a declaration factory so each nested interface can also be imported. */
const inlineObject: NestedDeclaration = (_suffix, fields, block) => {
  const members = fields.map(
    (f) => `${propertyKey(f.name)}${f.required ? '' : '?'}: ${fieldTsType(f)}`
  );
  if (block) members.unshift(`type: ${escapeStringLiteral(block.name)}`, '_block_id?: string');
  return `{ ${members.join('; ')} }`;
};

/** Maps a CMS field definition onto its TypeScript type. */
export function fieldTsType(field: FieldDefinition, declare = inlineObject): string {
  switch (field.type) {
    case 'object':
      return field.children?.length ? declare('', field.children) : 'Record<string, unknown>';
    case 'array':
      if (field.item?.type && field.item.type !== 'object') {
        const entry = fieldTsType({
          name: field.name,
          type: field.item.type,
          options: field.item.options,
        });
        return entry.includes(' | ') ? `(${entry})[]` : `${entry}[]`;
      }
      return field.item?.children?.length
        ? `${declare('Item', field.item.children)}[]`
        : 'Record<string, unknown>[]';
    case 'blocks': {
      if (!field.block_types?.length) return 'unknown[]';
      const members = field.block_types.map((block) =>
        declare(`Block${toPascalCase(block.name)}`, block.children, block)
      );
      return members.length === 1 ? `${members[0]}[]` : `(${members.join(' | ')})[]`;
    }
    case 'text':
    case 'textarea':
    case 'richtext': // HTML string
    case 'image': // URL / path string
    case 'file': // URL / path string
    case 'relation': // slug of the target entry
    case 'date': // ISO date string
    case 'datetime': // ISO datetime string
      return 'string';
    case 'number':
      return 'number';
    case 'boolean':
      return 'boolean';
    case 'select':
      if (field.options && field.options.length > 0) {
        return field.options.map(escapeStringLiteral).join(' | ');
      }
      return 'string';
    default:
      // Unknown / plugin-introduced field types stay permissive
      return 'unknown';
  }
}

function jsdoc(lines: string[], indent: string): string {
  const clean = lines.filter((line) => line.length > 0);
  if (clean.length === 0) return '';
  const body = clean
    .flatMap((line) => line.split(/\r?\n/))
    .map((line) => `${indent} * ${line.replace(/\*\//g, '*\\/')}`)
    .join('\n');
  return `${indent}/**\n${body}\n${indent} */\n`;
}

function renderField(field: FieldDefinition, declare: NestedDeclaration): string {
  const docLines: string[] = [];
  if (field.label) docLines.push(field.label);
  if (field.help_text) docLines.push(field.help_text);
  if (field.source) docLines.push(`Added by plugin: ${field.source}`);
  if (field.type === 'relation' && field.relation_type) {
    docLines.push(`Slug of a \`${field.relation_type}\` entry`);
  }
  const doc = jsdoc(docLines, '  ');
  const optional = field.required ? '' : '?';
  return `${doc}  ${propertyKey(field.name)}${optional}: ${fieldTsType(field, declare)};\n`;
}

function dedupeName(base: string, used: Set<string>): string {
  let name = base;
  let counter = 2;
  while (used.has(name)) {
    name = `${base}${counter}`;
    counter += 1;
  }
  used.add(name);
  return name;
}

/** Generates the full .d.ts file content for the given content types */
export function generateDts(types: ContentTypeResponse[], options: GenerateOptions = {}): string {
  // Reserve all top-level names first so adding a nested field can never rename
  // a public interface used by an existing theme.
  const used = new Set(['MDHAPSTypedContent', 'ContentTypeMap', 'ContentTypeName', 'TypedContent']);
  const entries = types.map((type) => {
    const interfaceName = dedupeName(`${toPascalCase(type.name)}Fields`, used);
    return { type, interfaceName };
  });

  let hasBlocks = false;
  function renderInterface(
    name: string,
    prefix: string,
    fields: FieldDefinition[],
    docLines: string[],
    discriminator?: string
  ): string {
    let declaration = `${jsdoc(docLines, '')}export interface ${name} {\n`;
    let children = '';
    if (options.indexSignature) {
      declaration += '  // Unknown keys are preserved by the API; see @mdhaps/codegen README\n';
      declaration += '  [key: string]: unknown;\n';
    }
    if (discriminator !== undefined) {
      hasBlocks = true;
      declaration += `  type: ${escapeStringLiteral(discriminator)};\n  _block_id?: string;\n  _design?: MDHAPSBlockDesign;\n`;
    }
    for (const field of fields) {
      declaration += renderField(field, (suffix, nestedFields, block) => {
        const nestedName = dedupeName(`${prefix}${toPascalCase(field.name)}${suffix}`, used);
        children += renderInterface(
          nestedName,
          nestedName,
          nestedFields,
          [block?.label ?? field.label ?? field.name],
          block?.name
        );
        return nestedName;
      });
    }
    return `${declaration}}\n\n${children}`;
  }

  let out = '';
  out += '/* eslint-disable */\n';
  out += '/**\n';
  out += ' * Generated by @mdhaps/codegen (mdhaps-codegen). Do not edit by hand.\n';
  if (options.apiUrl) {
    out += ` * Source: ${options.apiUrl}\n`;
  }
  out += ` * Content types: ${types.length}\n`;
  out += ' *\n';
  out += ' * Optional fields are marked with `?` because the API removes empty\n';
  out += ' * optional values from the `fields` object entirely.\n';
  out += ' */\n\n';

  out += '/** Content entry shape mirroring @mdhaps/sdk, with typed `fields` */\n';
  out += 'export interface MDHAPSTypedContent<TFields> {\n';
  out += '  id: string;\n';
  out += '  content_type_id: string;\n';
  out += '  slug: string;\n';
  out += "  status: 'draft' | 'published';\n";
  out += '  version: number;\n';
  out += '  fields: TFields;\n';
  out += '  meta?: {\n';
  out += '    title?: string;\n';
  out += '    description?: string;\n';
  out += '    image?: string;\n';
  out += '    [key: string]: unknown;\n';
  out += '  } | null;\n';
  out += '  published_at: string | null;\n';
  out += '  publish_at: string | null;\n';
  out += '  unpublish_at: string | null;\n';
  out += '  created_at: string;\n';
  out += '  updated_at: string;\n';
  out += '  created_by: string;\n';
  out += '  updated_by: string;\n';
  out += '}\n\n';

  for (const { type, interfaceName } of entries) {
    const docLines: string[] = [];
    if (type.label) docLines.push(type.label);
    if (type.description) docLines.push(type.description);
    if (type.source) docLines.push(`Provided by plugin: ${type.source}`);
    out += renderInterface(
      interfaceName,
      toPascalCase(type.name),
      type.fields ?? [],
      docLines.length > 0 ? docLines : [`Fields of the \`${type.name}\` content type`]
    );
  }

  if (hasBlocks) {
    // Generated declarations also work for consumers outside the workspace.
    out += `export interface MDHAPSDesignSettings {
  padX?: number;
  padY?: number;
  gap?: number;
  radius?: number;
  columns?: 1 | 2 | 3 | 4;
  tracks?: number[];
  artwork?: 'theme' | 'pottery' | 'product' | 'cabin';
  span?: number;
  vertical?: 'start' | 'center' | 'end' | 'stretch';
  hidden?: boolean;
  background?: string;
  backgroundImage?: string | null;
  color?: string;
  font?: 'sans' | 'serif' | 'mono';
  size?: number;
  headingSize?: number;
  align?: 'start' | 'center' | 'end';
  weight?: 400 | 500 | 600 | 700 | 800;
}

export interface MDHAPSBlockDesign extends MDHAPSDesignSettings {
  tablet?: MDHAPSDesignSettings;
  mobile?: MDHAPSDesignSettings;
}

`;
  }

  out += "/** Machine name -> fields interface, e.g. TypedContent<'post'> */\n";
  out += 'export interface ContentTypeMap {\n';
  for (const { type, interfaceName } of entries) {
    out += `  ${propertyKey(type.name)}: ${interfaceName};\n`;
  }
  out += '}\n\n';

  out += 'export type ContentTypeName = keyof ContentTypeMap;\n\n';
  out += "/** Content entry typed by its machine name: TypedContent<'post'> */\n";
  out +=
    'export type TypedContent<K extends ContentTypeName> = MDHAPSTypedContent<ContentTypeMap[K]>;\n';

  return out;
}
