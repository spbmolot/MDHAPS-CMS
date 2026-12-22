import { writeFile } from 'node:fs/promises';
import { resolve } from 'node:path';

import { fetchContentTypes, CodegenError } from './fetch-types.js';
import { generateDts } from './generate.js';

export interface CliDeps {
  fetchImpl?: typeof fetch;
  stdout?: (line: string) => void;
  stderr?: (line: string) => void;
  writeFileImpl?: typeof writeFile;
  env?: NodeJS.ProcessEnv;
}

const USAGE = `mdhaps-codegen - generate TypeScript types from MDHAPS content types

Usage:
  mdhaps-codegen [options]

Options:
  --api-url <url>       Base URL of the MDHAPS API (env: MDHAPS_API_URL)
  --api-key <key>       API key with content_types:read (env: MDHAPS_API_KEY)
  --out <path>          Output file (default: mdhaps-types.d.ts)
  --index-signature     Add [key: string]: unknown to generated interfaces
  -h, --help            Show this help

Example:
  mdhaps-codegen --api-url http://localhost:8020 --api-key <key> --out src/mdhaps-types.d.ts
`;

export function parseArgs(argv: string[]): {
  apiUrl?: string;
  apiKey?: string;
  out: string;
  indexSignature: boolean;
  help: boolean;
} {
  const result = {
    apiUrl: undefined as string | undefined,
    apiKey: undefined as string | undefined,
    out: 'mdhaps-types.d.ts',
    indexSignature: false,
    help: false,
  };
  for (let i = 0; i < argv.length; i += 1) {
    const arg = argv[i];
    switch (arg) {
      case '--api-url':
        result.apiUrl = argv[++i];
        break;
      case '--api-key':
        result.apiKey = argv[++i];
        break;
      case '--out':
        result.out = argv[++i] ?? result.out;
        break;
      case '--index-signature':
        result.indexSignature = true;
        break;
      case '-h':
      case '--help':
        result.help = true;
        break;
      default:
        if (arg.startsWith('--api-url=')) result.apiUrl = arg.slice('--api-url='.length);
        else if (arg.startsWith('--api-key=')) result.apiKey = arg.slice('--api-key='.length);
        else if (arg.startsWith('--out=')) result.out = arg.slice('--out='.length);
        else throw new CodegenError(`Unknown argument: ${arg}\n\n${USAGE}`);
    }
  }
  return result;
}

/** Runs the CLI. Returns the process exit code; never leaks the API key. */
export async function run(argv: string[], deps: CliDeps = {}): Promise<number> {
  const stdout = deps.stdout ?? ((line: string) => console.log(line));
  const stderr = deps.stderr ?? ((line: string) => console.error(line));
  const env = deps.env ?? process.env;
  const write = deps.writeFileImpl ?? writeFile;

  let args;
  try {
    args = parseArgs(argv);
  } catch (error) {
    stderr(error instanceof Error ? error.message : String(error));
    return 1;
  }

  if (args.help) {
    stdout(USAGE);
    return 0;
  }

  const apiUrl = args.apiUrl ?? env.MDHAPS_API_URL;
  const apiKey = args.apiKey ?? env.MDHAPS_API_KEY;

  if (!apiUrl) {
    stderr('Missing API URL: pass --api-url or set MDHAPS_API_URL.');
    return 1;
  }
  if (!apiKey) {
    stderr(
      'Missing API key: pass --api-key or set MDHAPS_API_KEY (content_types:read or read:content).'
    );
    return 1;
  }

  try {
    return await generate(
      apiUrl,
      apiKey,
      args.out,
      args.indexSignature,
      stdout,
      stderr,
      write,
      deps.fetchImpl
    );
  } catch (error) {
    if (error instanceof CodegenError) {
      stderr(`mdhaps-codegen: ${error.message}`);
    } else {
      stderr(
        `mdhaps-codegen: unexpected error: ${error instanceof Error ? error.message : String(error)}`
      );
    }
    return 1;
  }
}

async function generate(
  apiUrl: string,
  apiKey: string,
  out: string,
  indexSignature: boolean,
  stdout: (line: string) => void,
  stderr: (line: string) => void,
  write: typeof writeFile,
  fetchImpl?: typeof fetch
): Promise<number> {
  const types = await fetchContentTypes(apiUrl, apiKey, fetchImpl);
  if (types.length === 0) {
    stderr('mdhaps-codegen: the API returned no content types; writing an empty map.');
  }
  const dts = generateDts(types, { indexSignature, apiUrl });
  const target = resolve(process.cwd(), out);
  await write(target, dts, 'utf8');
  stdout(`mdhaps-codegen: wrote ${types.length} content type(s) to ${target}`);
  return 0;
}
