#!/usr/bin/env node

import { StdioServerTransport } from '@modelcontextprotocol/sdk/server/stdio.js';

import { MDHAPSApiClient } from './client.js';
import { loadConfig } from './config.js';
import { redactSecret } from './errors.js';
import { createMcpServer } from './server.js';

export async function main(): Promise<void> {
  const configuredKey = process.env.MDHAPS_API_KEY ?? '';
  try {
    const config = loadConfig();
    const apiClient = new MDHAPSApiClient({
      apiUrl: config.apiUrl,
      apiKey: config.apiKey,
      timeoutMs: config.timeoutMs,
      maxResponseBytes: config.maxResponseBytes,
    });
    const server = createMcpServer(apiClient);
    await server.connect(new StdioServerTransport());
  } catch (error) {
    const message = error instanceof Error ? error.message : String(error);
    console.error(`mdhaps-mcp-server: ${redactSecret(message, configuredKey)}`);
    process.exitCode = 1;
  }
}

void main();
