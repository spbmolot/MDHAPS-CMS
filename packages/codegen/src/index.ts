#!/usr/bin/env node
import { run } from './cli.js';

run(process.argv.slice(2)).then(
  (code) => process.exit(code),
  (error) => {
    console.error(
      `mdhaps-codegen: unexpected error: ${error instanceof Error ? error.message : String(error)}`
    );
    process.exit(1);
  }
);
