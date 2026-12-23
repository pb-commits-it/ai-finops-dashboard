import { createHash } from 'node:crypto';
import { existsSync, readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { defineConfig } from 'vitest/config';

const rootDir = fileURLToPath(new URL('.', import.meta.url));
const webDir = resolve(rootDir, 'web');

function sha256IfExists(relPath: string): string {
  const abs = resolve(rootDir, relPath);
  if (!existsSync(abs)) {
    return '';
  }
  return createHash('sha256').update(readFileSync(abs)).digest('hex');
}

const pinnedViewLedgerSha256 = sha256IfExists(
  'web/public/projections/srh-run2.view.v1.json',
);
const pinnedLedgerSha256 = sha256IfExists('projections/srh-run2.finops.v1.json');
const pinnedTariffsSha256 = sha256IfExists('tariffs/cloud-pricing.v1.json');
const pinnedSourcesSha256 = sha256IfExists('sources/p10-bundles.v1.json');
const pinnedSampleLedgerSha256 = sha256IfExists(
  'samples/finops-sample-v1/finops.ledger.v1.json',
);

export default defineConfig({
  root: webDir,
  base: process.env.VITE_BASE ?? './',
  define: {
    __PINNED_VIEW_LEDGER_SHA256__: JSON.stringify(pinnedViewLedgerSha256),
    __PINNED_LEDGER_SHA256__: JSON.stringify(pinnedLedgerSha256),
    __PINNED_TARIFFS_SHA256__: JSON.stringify(pinnedTariffsSha256),
    __PINNED_SOURCES_SHA256__: JSON.stringify(pinnedSourcesSha256),
    __PINNED_SAMPLE_LEDGER_SHA256__: JSON.stringify(pinnedSampleLedgerSha256),
  },
  oxc: { jsx: { runtime: 'automatic', importSource: 'preact' } },
  build: {
    outDir: resolve(rootDir, 'dist'),
    emptyOutDir: true,
    target: 'es2022',
    modulePreload: { polyfill: false },
    assetsInlineLimit: 0,
    reportCompressedSize: true,
    rollupOptions: {
      input: {
        index: resolve(webDir, 'index.html'),
        overview: resolve(webDir, 'overview.html'),
        tokensLatency: resolve(webDir, 'tokens-latency.html'),
        simulator: resolve(webDir, 'simulator.html'),
        method: resolve(webDir, 'method.html'),
      },
    },
  },
  test: {
    root: rootDir,
    include: ['web/test/**/*.test.ts'],
    environment: 'node',
  },
});
