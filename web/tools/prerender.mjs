import { createHash } from 'node:crypto';
import {
  existsSync,
  readdirSync,
  readFileSync,
  rmSync,
  writeFileSync,
} from 'node:fs';
import { resolve } from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';

const rootDir = fileURLToPath(new URL('../..', import.meta.url));
const distDir = resolve(rootDir, 'dist');
const ssrDir = resolve(rootDir, '.build/ssr');

function sha256File(absPath) {
  return createHash('sha256').update(readFileSync(absPath)).digest('hex');
}

function makeDistFetch(baseDir) {
  return async (url) => {
    const cleanRel = String(url).replace(/^\.\//, '').replace(/^\//, '');
    const target = resolve(baseDir, cleanRel);
    if (!target.startsWith(baseDir) || !existsSync(target)) {
      return new Response('Not found', { status: 404 });
    }
    return new Response(readFileSync(target), { status: 200 });
  };
}

async function run() {
  const pins = {
    ledgerSha256: sha256File(
      resolve(distDir, 'projections/srh-run2.view.v1.json'),
    ),
    sampleLedgerSha256: sha256File(
      resolve(distDir, 'samples/finops-sample-v1/finops.ledger.v1.json'),
    ),
    tariffsSha256: sha256File(
      resolve(distDir, 'tariffs/cloud-pricing.v1.json'),
    ),
    sourcesSha256: sha256File(resolve(distDir, 'sources/p10-bundles.v1.json')),
  };

  const mod = await import(
    pathToFileURL(resolve(ssrDir, 'prerender-entry.js')).href
  );
  const bundle = await mod.loadDashboardBundle({
    fetchFn: makeDistFetch(distDir),
    subtleImpl: globalThis.crypto.subtle,
    pins,
    requireUpstreamManifests: false,
  });

  const assetFonts = readdirSync(resolve(distDir, 'assets'))
    .filter((f) => f.endsWith('.woff2'))
    .sort();
  const preloadTags = assetFonts
    .map(
      (f) =>
        `<link rel="preload" href="./assets/${f}" as="font" type="font/woff2" crossorigin />`,
    )
    .join('\n    ');

  const screens = mod.renderAllScreens(bundle);
  for (const [file, markup] of Object.entries(screens)) {
    const htmlPath = resolve(distDir, file);
    const tpl = readFileSync(htmlPath, 'utf8').replace(
      '</head>',
      () => `    ${preloadTags}\n  </head>`,
    );
    writeFileSync(
      htmlPath,
      mod.injectPrerenderedMarkup(tpl, markup, pins),
      'utf8',
    );
  }
  rmSync(resolve(rootDir, '.build'), { recursive: true, force: true });
}

run().catch((err) => {
  process.stderr.write(`${String(err?.stack ?? err)}\n`);
  process.exit(1);
});
