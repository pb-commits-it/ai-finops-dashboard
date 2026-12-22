import { createHash } from 'node:crypto';
import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { describe, expect, it } from 'vitest';
import { loadDashboardBundle } from '../src/load-ledger.ts';
import { verifySha256Hex } from '../src/verify-digest.ts';

const rootDir = fileURLToPath(new URL('../..', import.meta.url));

function readAsset(rel: string): Uint8Array<ArrayBuffer> {
  const raw = readFileSync(resolve(rootDir, rel));
  const ab = new ArrayBuffer(raw.byteLength);
  const out = new Uint8Array(ab);
  out.set(raw);
  return out;
}

function sha256(bytes: Uint8Array): string {
  return createHash('sha256').update(bytes).digest('hex');
}

describe('WebCrypto SHA-256 verification and unreachable-#10 fallback', () => {
  it('rejects tampered bytes in verifySha256Hex', async () => {
    const data = new TextEncoder().encode('{"ok":true}');
    const goodSha = sha256(data);
    await expect(
      verifySha256Hex(data, goodSha, globalThis.crypto.subtle),
    ).resolves.toBe(goodSha);
    const bad = new TextEncoder().encode('{"ok":false}');
    await expect(
      verifySha256Hex(bad, goodSha, globalThis.crypto.subtle),
    ).rejects.toThrow(/SHA-256 mismatch/);
  });

  it('automatically falls back to sample ledger when co-hosted #10 manifests return 503 or bad SHA', async () => {
    const recBytes = readAsset('projections/srh-run2.finops.v1.json');
    const smpBytes = readAsset('samples/finops-sample-v1/finops.ledger.v1.json');
    const tfBytes = readAsset('tariffs/cloud-pricing.v1.json');
    const srcBytes = readAsset('sources/p10-bundles.v1.json');

    const pins = {
      ledgerSha256: sha256(recBytes),
      sampleLedgerSha256: sha256(smpBytes),
      tariffsSha256: sha256(tfBytes),
      sourcesSha256: sha256(srcBytes),
    };

    const mockFetchOffline: typeof fetch = async (input) => {
      const url = String(input);
      if (url.startsWith('/support/shadow-replay-harness/')) {
        return new Response('Upstream unavailable', { status: 503 });
      }
      if (url.endsWith('srh-run2.view.v1.json') || url.endsWith('srh-run2.finops.v1.json')) {
        return new Response(recBytes, { status: 200 });
      }
      if (url.endsWith('finops-sample-v1/finops.ledger.v1.json')) {
        return new Response(smpBytes, { status: 200 });
      }
      if (url.endsWith('cloud-pricing.v1.json')) {
        return new Response(tfBytes, { status: 200 });
      }
      if (url.endsWith('p10-bundles.v1.json')) {
        return new Response(srcBytes, { status: 200 });
      }
      return new Response('Not found', { status: 404 });
    };

    const loaded = await loadDashboardBundle({
      fetchFn: mockFetchOffline,
      subtleImpl: globalThis.crypto.subtle,
      pins,
      requireUpstreamManifests: true,
    });

    expect(loaded.initialMode).toBe('sample');
    expect(loaded.upstreamReachable).toBe(false);
    expect(loaded.sampleLedger.recorded).toBe(false);
    expect(loaded.sampleLedger.models[2].model_id).toBe(
      'sample-large-14b (synthetic)',
    );
  });
});
