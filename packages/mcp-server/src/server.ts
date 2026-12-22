import { McpServer } from '@modelcontextprotocol/sdk/server/mcp.js';

import type { MDHAPSApiClient } from './client.js';
import { registerMdhapTools } from './tools.js';

export const SERVER_NAME = 'mdhaps-mcp-server';
export const SERVER_VERSION = '1.0.0';

export function createMcpServer(client: MDHAPSApiClient): McpServer {
  const server = new McpServer(
    { name: SERVER_NAME, version: SERVER_VERSION },
    {
      instructions:
        'Use these read-only tools to inspect MDHAPS content through the public REST API. This server intentionally provides no create, update, publish, unpublish, delete, or media-mutation tools.',
    }
  );
  registerMdhapTools(server, client);
  return server;
}
