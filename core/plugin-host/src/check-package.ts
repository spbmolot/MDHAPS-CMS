import { loadPlugins } from './loader';

async function main() {
  const [, , directory, expected] = process.argv;
  if (!directory || !expected) throw new Error('Expected plugins directory and slug');
  const plugins = await loadPlugins(directory);
  if (plugins.length !== 1 || plugins[0].slug !== expected)
    throw new Error('Expected one plugin matching the release name');
  if (plugins[0].error) throw new Error(plugins[0].error);
  console.log(`Loaded ${expected} ${plugins[0].manifest.version}`);
}

main().catch((error: Error) => {
  console.error(error.message);
  process.exitCode = 1;
});
