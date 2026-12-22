import type {
  DashboardBundle,
  FinopsLedgerDoc,
  ProvenanceMode,
  SourcesDoc,
  TariffsDoc,
} from './types.ts';
import { verifySha256Hex } from './verify-digest.ts';

declare const __PINNED_VIEW_LEDGER_SHA256__: string | undefined;
declare const __PINNED_LEDGER_SHA256__: string | undefined;
declare const __PINNED_SAMPLE_LEDGER_SHA256__: string | undefined;
declare const __PINNED_TARIFFS_SHA256__: string | undefined;
declare const __PINNED_SOURCES_SHA256__: string | undefined;

export interface TrustRootPins {
  ledgerSha256: string;
  sampleLedgerSha256: string;
  tariffsSha256: string;
  sourcesSha256: string;
}

export interface LoadDashboardOptions {
  fetchFn?: typeof fetch;
  subtleImpl?: SubtleCrypto;
  pins?: TrustRootPins;
  ledgerUrl?: string;
  requireUpstreamManifests?: boolean;
  forcedMode?: ProvenanceMode;
}

function readMeta(name: string): string | null {
  if (typeof document === 'undefined') return null;
  const el = document.querySelector(`meta[name="${name}"]`);
  return el?.getAttribute('content') ?? null;
}

function resolvePins(explicit?: TrustRootPins): TrustRootPins {
  if (explicit) return explicit;
  const ledgerSha256 =
    readMeta('finops-ledger-sha256') ??
    (typeof __PINNED_VIEW_LEDGER_SHA256__ !== 'undefined' &&
    __PINNED_VIEW_LEDGER_SHA256__
      ? __PINNED_VIEW_LEDGER_SHA256__
      : typeof __PINNED_LEDGER_SHA256__ !== 'undefined'
        ? __PINNED_LEDGER_SHA256__
        : '');
  const sampleLedgerSha256 =
    readMeta('finops-sample-ledger-sha256') ??
    (typeof __PINNED_SAMPLE_LEDGER_SHA256__ !== 'undefined'
      ? __PINNED_SAMPLE_LEDGER_SHA256__
      : '');
  const tariffsSha256 =
    readMeta('finops-tariffs-sha256') ??
    (typeof __PINNED_TARIFFS_SHA256__ !== 'undefined'
      ? __PINNED_TARIFFS_SHA256__
      : '');
  const sourcesSha256 =
    readMeta('finops-sources-sha256') ??
    (typeof __PINNED_SOURCES_SHA256__ !== 'undefined'
      ? __PINNED_SOURCES_SHA256__
      : '');
  if (!ledgerSha256 || !sampleLedgerSha256 || !tariffsSha256 || !sourcesSha256) {
    throw new Error('Missing SHA-256 trust-root pins');
  }
  return { ledgerSha256, sampleLedgerSha256, tariffsSha256, sourcesSha256 };
}

async function fetchVerifiedJson<T>(
  url: string,
  expectedSha256: string,
  fetchFn: typeof fetch,
  subtle: SubtleCrypto | undefined,
): Promise<T> {
  const res = await fetchFn(url);
  if (!res.ok) {
    throw new Error(`HTTP ${res.status} fetching ${url}`);
  }
  const bytes = new Uint8Array(await res.arrayBuffer());
  await verifySha256Hex(bytes, expectedSha256, subtle);
  return JSON.parse(new TextDecoder('utf-8', { fatal: true }).decode(bytes)) as T;
}

async function checkUpstreamManifests(
  sources: SourcesDoc,
  fetchFn: typeof fetch,
  subtle: SubtleCrypto | undefined,
): Promise<{ ok: boolean; reason: string | null }> {
  try {
    await Promise.all(
      sources.subject_bundles.map(async (sub) => {
        const res = await fetchFn(sub.manifest_url);
        if (!res.ok) {
          throw new Error(`HTTP ${res.status} on ${sub.manifest_url}`);
        }
        const bytes = new Uint8Array(await res.arrayBuffer());
        await verifySha256Hex(bytes, sub.manifest_sha256, subtle);
      }),
    );
    return { ok: true, reason: null };
  } catch (err) {
    return {
      ok: false,
      reason: err instanceof Error ? err.message : String(err),
    };
  }
}

function detectRuntimeFlags(): {
  requireUpstream: boolean;
  forcedMode?: ProvenanceMode;
} {
  if (typeof window === 'undefined') {
    return { requireUpstream: false };
  }
  const params = new URLSearchParams(window.location.search);
  const m = params.get('mode');
  const forcedMode: ProvenanceMode | undefined =
    m === 'sample' || m === 'recorded' ? m : undefined;
  const standaloneParam = params.get('standalone') === '1';
  const cohostedPath = window.location.pathname.startsWith(
    '/support/ai-finops-dashboard',
  );
  const requireUpstream =
    params.get('upstream') === 'require' || (cohostedPath && !standaloneParam);
  return { requireUpstream, forcedMode };
}

export async function loadDashboardBundle(
  options: LoadDashboardOptions = {},
): Promise<DashboardBundle> {
  const fetchFn = options.fetchFn ?? globalThis.fetch.bind(globalThis);
  const subtle =
    'subtleImpl' in options ? options.subtleImpl : globalThis.crypto?.subtle;
  const pins = resolvePins(options.pins);
  const runtime = detectRuntimeFlags();
  const requireUpstream =
    options.requireUpstreamManifests ?? runtime.requireUpstream;
  const forcedMode = options.forcedMode ?? runtime.forcedMode;
  const ledgerUrl = options.ledgerUrl ?? 'projections/srh-run2.view.v1.json';

  const [sampleLedger, tariffsDoc, sourcesDoc] = await Promise.all([
    fetchVerifiedJson<FinopsLedgerDoc>(
      'samples/finops-sample-v1/finops.ledger.v1.json',
      pins.sampleLedgerSha256,
      fetchFn,
      subtle,
    ),
    fetchVerifiedJson<TariffsDoc>(
      'tariffs/cloud-pricing.v1.json',
      pins.tariffsSha256,
      fetchFn,
      subtle,
    ),
    fetchVerifiedJson<SourcesDoc>(
      'sources/p10-bundles.v1.json',
      pins.sourcesSha256,
      fetchFn,
      subtle,
    ),
  ]);

  let recordedLedger: FinopsLedgerDoc | null = null;
  let fallbackReason: string | null = null;
  try {
    recordedLedger = await fetchVerifiedJson<FinopsLedgerDoc>(
      ledgerUrl,
      pins.ledgerSha256,
      fetchFn,
      subtle,
    );
  } catch (err) {
    fallbackReason = err instanceof Error ? err.message : String(err);
  }

  let upstreamReachable = false;
  if (requireUpstream) {
    const up = await checkUpstreamManifests(sourcesDoc, fetchFn, subtle);
    upstreamReachable = up.ok;
    if (!up.ok) {
      recordedLedger = null;
      if (!fallbackReason) {
        fallbackReason = up.reason;
      }
    }
  }

  const recordedAvailable = recordedLedger !== null && Boolean(subtle);
  const initialMode: ProvenanceMode = !recordedAvailable
    ? 'sample'
    : (forcedMode ?? 'recorded');

  return {
    recordedLedger: recordedAvailable ? recordedLedger : null,
    sampleLedger,
    tariffsDoc,
    sourcesDoc,
    initialMode,
    fallbackReason,
    upstreamReachable,
    browserVerified: Boolean(subtle),
  };
}
