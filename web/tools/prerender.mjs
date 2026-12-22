import { readFileSync, rmSync, writeFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';

const rootDir = fileURLToPath(new URL('../..', import.meta.url));
const distDir = resolve(rootDir, 'dist');
const ssrDir = resolve(rootDir, '.build/ssr');

async function run() {
  const mod = await import(pathToFileURL(resolve(ssrDir, 'prerender-entry.js')).href);
  const screens = mod.renderSkeletonScreens();
  for (const [file, markup] of Object.entries(screens)) {
    const htmlPath = resolve(distDir, file);
    const tpl = readFileSync(htmlPath, 'utf8');
    writeFileSync(
      htmlPath,
      tpl.replace('<div id="app"></div>', () => `<div id="app">${markup}</div>`),
      'utf8',
    );
  }
  rmSync(resolve(rootDir, '.build'), { recursive: true, force: true });
}

run().catch((err) => {
  process.stderr.write(`${String(err?.stack ?? err)}\n`);
  process.exit(1);
});
