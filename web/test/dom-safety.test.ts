import { readdirSync, readFileSync, statSync } from 'node:fs';
import { join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { describe, expect, it } from 'vitest';
import { renderAllScreens } from '../src/prerender-entry.tsx';
import type { DashboardBundle, FinopsLedgerDoc, SourcesDoc, TariffsDoc } from '../src/types.ts';

const rootDir = fileURLToPath(new URL('../..', import.meta.url));

function walkTsFiles(dir: string): string[] {
  const out: string[] = [];
  for (const name of readdirSync(dir)) {
    const p = join(dir, name);
    if (statSync(p).isDirectory()) {
      out.push(...walkTsFiles(p));
    } else if (p.endsWith('.ts') || p.endsWith('.tsx')) {
      out.push(p);
    }
  }
  return out;
}

describe('DOM safety (0 innerHTML) and prerendered screens', () => {
  it('contains zero innerHTML, outerHTML, insertAdjacentHTML, or dangerouslySetInnerHTML in web/src', () => {
    const files = walkTsFiles(resolve(rootDir, 'web/src'));
    expect(files.length).toBeGreaterThanOrEqual(8);
    for (const file of files) {
      const src = readFileSync(file, 'utf8');
      expect(src).not.toMatch(/innerHTML|outerHTML|insertAdjacentHTML|dangerouslySetInnerHTML/);
    }
  });

  it('prerenders overview, tokens-latency, simulator, and method with exact recorded facts', () => {
    const recordedLedger = JSON.parse(
      readFileSync(resolve(rootDir, 'projections/srh-run2.finops.v1.json'), 'utf8'),
    ) as FinopsLedgerDoc;
    const sampleLedger = JSON.parse(
      readFileSync(resolve(rootDir, 'samples/finops-sample-v1/finops.ledger.v1.json'), 'utf8'),
    ) as FinopsLedgerDoc;
    const tariffsDoc = JSON.parse(
      readFileSync(resolve(rootDir, 'tariffs/cloud-pricing.v1.json'), 'utf8'),
    ) as TariffsDoc;
    const sourcesDoc = JSON.parse(
      readFileSync(resolve(rootDir, 'sources/p10-bundles.v1.json'), 'utf8'),
    ) as SourcesDoc;

    const bundle: DashboardBundle = {
      recordedLedger,
      sampleLedger,
      tariffsDoc,
      sourcesDoc,
      initialMode: 'recorded',
      fallbackReason: null,
      upstreamReachable: false,
      browserVerified: true,
    };
    const screens = renderAllScreens(bundle);
    expect(screens['overview.html']).toContain('$676.23');
    expect(screens['overview.html']).toContain('one 12 GB RTX 5070');
    expect(screens['tokens-latency.html']).toContain('1,613,124');
    expect(screens['simulator.html']).toContain('Qwen3-14B + write gate (annual)');
    expect(screens['method.html']).toContain('finops.method.v1');
  });
});
