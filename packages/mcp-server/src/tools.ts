import type { McpServer } from '@modelcontextprotocol/sdk/server/mcp.js';
import type { CallToolResult } from '@modelcontextprotocol/sdk/types.js';
import { z } from 'zod';

import type { MDHAPSApiClient } from './client.js';

const contentType = z
  .string()
  .min(1)
  .max(100)
  .describe('Content type name, for example "post" or "page".');
const contentSlug = z.string().min(1).max(255).describe('Content slug.');
const contentStatus = z.enum(['draft', 'published']);

const emptyInput = z.preprocess(
  (value) => (value === undefined ? {} : value),
  z.object({}).strict()
);

const listContentInput = z
  .object({
    type: contentType,
    status: contentStatus.optional().describe('Optional status filter supported by the REST API.'),
    page: z.number().int().min(1).default(1).describe('1-based page number.'),
    limit: z.number().int().min(1).max(1000).default(10).describe('Items per page, maximum 1000.'),
  })
  .strict();

const getContentInput = z
  .object({
    type: contentType,
    slug: contentSlug,
  })
  .strict();

const searchInput = z
  .object({
    query: z.string().min(1).describe('Full-text search query.'),
    locale: z
      .string()
      .min(2)
      .max(20)
      .optional()
      .describe('Optional locale filter forwarded to the REST search endpoint.'),
    type: contentType.optional().describe('Optional content type filter.'),
    limit: z.number().int().min(1).max(100).default(20).describe('Maximum hits, maximum 100.'),
    offset: z.number().int().min(0).default(0).describe('Zero-based result offset.'),
  })
  .strict();

function structuredData(data: unknown): Record<string, unknown> {
  const normalized = data === undefined ? null : data;
  if (normalized !== null && typeof normalized === 'object' && !Array.isArray(normalized)) {
    return normalized as Record<string, unknown>;
  }
  return { result: normalized };
}

export function jsonToolResult(data: unknown): CallToolResult {
  const normalized = data === undefined ? null : data;
  return {
    content: [{ type: 'text', text: JSON.stringify(normalized, null, 2) }],
    structuredContent: structuredData(normalized),
  };
}

const readOnlyAnnotations = { readOnlyHint: true, openWorldHint: true } as const;

export function registerMdhapTools(server: McpServer, client: MDHAPSApiClient): void {
  server.registerTool(
    'list_content_types',
    {
      title: 'List content types',
      description:
        'List all MDHAPS content type definitions, including their field schemas. Requires API key scope read:content.',
      inputSchema: emptyInput,
      annotations: readOnlyAnnotations,
    },
    async () => jsonToolResult(await client.listContentTypes())
  );

  server.registerTool(
    'list_content',
    {
      title: 'List content',
      description:
        'List content items of one type using only the REST page/limit pagination and optional draft/published status filter. Draft visibility requires API key scope read:content.',
      inputSchema: listContentInput,
      annotations: readOnlyAnnotations,
    },
    async (args) => jsonToolResult(await client.listContent(args))
  );

  server.registerTool(
    'get_content',
    {
      title: 'Get content',
      description:
        'Get one content item by content type and slug. Draft visibility requires API key scope read:content.',
      inputSchema: getContentInput,
      annotations: readOnlyAnnotations,
    },
    async (args) => jsonToolResult(await client.getContent(args.type, args.slug))
  );

  server.registerTool(
    'search',
    {
      title: 'Search content',
      description:
        'Run read-only full-text content search through /api/search. Supports only query, optional locale, optional content type, limit, and offset. Draft visibility requires API key scope read:search.',
      inputSchema: searchInput,
      annotations: readOnlyAnnotations,
    },
    async (args) => jsonToolResult(await client.searchContent(args))
  );
}
