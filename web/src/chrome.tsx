import type { ComponentChildren } from 'preact';
import { CotterKeyLogo, DemoPlate, FieldLogo } from './marks.tsx';
import type { FinopsLedgerDoc, PageId, ProvenanceMode } from './types.ts';

export function PageShell(props: {
  active: PageId;
  crumb: string;
  mode: ProvenanceMode;
  recordedLedger: FinopsLedgerDoc | null;
  fallbackReason?: string | null;
  browserVerified: boolean;
  children: ComponentChildren;
}) {
  const {
    active,
    crumb,
    mode,
    recordedLedger,
    fallbackReason,
    browserVerified,
    children,
  } = props;
  const isRec =
    mode === 'recorded' && recordedLedger !== null && browserVerified;
  const heldOutCount = recordedLedger?.upstream_p10?.held_out_tickets ?? 300;
  const modeSuffix = isRec ? '' : '?mode=sample';

  return (
    <>
      <a class="skip" href="#main">
        Skip to content
      </a>
      <header class="hub-bar on-dark">
        <a
          class="hub-home"
          href={`overview.html${modeSuffix}`}
          aria-label="field: all 12 projects"
        >
          <FieldLogo size="sm" />
        </a>
        <p class="hub-crumbs">
          <span>Engagement A · Cotter &amp; Key</span>
          <span class="hub-crumbs-sep" aria-hidden="true">
            /
          </span>
          <span>Project 9 · AI FinOps · {crumb}</span>
        </p>
        <DemoPlate />
        <nav class="hub-links" aria-label="Portfolio">
          <a href={`overview.html${modeSuffix}`}>
            <span class="hub-links-long">All </span>12 projects
          </a>
          <a class="hub-link-brand" href={`overview.html${modeSuffix}`}>
            Brand<span class="hub-links-long"> board</span>
          </a>
        </nav>
      </header>

      <nav class="ck-bar" aria-label="Cotter & Key Project 9">
        <a
          class="ck-home"
          href={`overview.html${modeSuffix}`}
          aria-label="Cotter & Key: FinOps overview"
        >
          <CotterKeyLogo />
        </a>
        <div class="ck-tabs">
          <a
            class="ck-tab"
            href={`overview.html${modeSuffix}`}
            aria-current={active === 'overview' ? 'page' : undefined}
          >
            Overview
          </a>
          <a
            class="ck-tab"
            href={`tokens-latency.html${modeSuffix}`}
            aria-current={active === 'tokens-latency' ? 'page' : undefined}
          >
            Tokens<span class="hide-m"> &amp; Latency</span>
          </a>
          <a
            class="ck-tab"
            href={`simulator.html${modeSuffix}`}
            aria-current={active === 'simulator' ? 'page' : undefined}
          >
            Simulator
          </a>
          <a
            class="ck-tab"
            href={`method.html${modeSuffix}`}
            aria-current={active === 'method' ? 'page' : undefined}
          >
            Method
          </a>
        </div>
        <p class="ck-bar-note">
          <span class="ck-bar-dot" aria-hidden="true" />
          <span id="ck-bar-note-text">
            {isRec
              ? 'Support desk · FinOps over recorded #10 runs'
              : 'Support desk · FinOps standalone sample fallback'}
          </span>
        </p>
      </nav>

      <div class="prov-strip" role="region" aria-label="Data provenance and demo labels">
        <div class="prov-left">
          <strong id="prov-kind">
            {isRec ? 'Recorded model run' : 'Sample data · not a model run'}
          </strong>
          {isRec && recordedLedger ? (
            <span id="prov-rec-detail">
              2026-12-19 UTC ·{' '}
              <span data-fact="hardware">{recordedLedger.hardware}</span> ·{' '}
              <span data-fact="set.held_out">{heldOutCount}</span> synthetic
              tickets · llama-server Q4_K_M
            </span>
          ) : (
            <span id="prov-smp-detail">
              field.example-run.v1 · 24 synthetic tickets · deterministic fallback
            </span>
          )}
        </div>
        <div class="prov-right">
          <span
            class={isRec ? 'pbadge pbadge-meas' : 'pbadge pbadge-sample'}
            id="prov-badge-primary"
          >
            {isRec ? 'Measured · #10 SHA' : 'Sample · example-run.v1'}
          </span>
          <span class="pbadge pbadge-tariff">Tariff · 2026-12-21</span>
          <span class="pbadge pbadge-param">Parametric · slider</span>
        </div>
      </div>

      {!isRec && active !== 'simulator' && (
        <section
          class="fallback-banner is-sample"
          role="status"
          aria-label="Standalone sample-log fallback notice"
        >
          <div>
            <p class="eyebrow">ADR 010 §1 &amp; §4 · Standalone fallback active</p>
            <p class="fb-line">
              Sample data · standalone fallback (field.example-run.v1 · 24
              synthetic tickets · not a recorded model run)
              {fallbackReason ? ` — upstream #10 check: ${fallbackReason}` : ''}
            </p>
          </div>
          <span class="pbadge pbadge-sample">recorded: false</span>
        </section>
      )}

      {!browserVerified && (
        <div class="prov-strip" role="status">
          <span>
            WebCrypto SHA-256 unavailable in this context · rendering
            build-verified projection.
          </span>
        </div>
      )}

      <main id="main">{children}</main>

      <footer class="hub-foot on-dark">
        <div class="hub-foot-mark">
          <FieldLogo size="lg" />
          <p class="hub-foot-line">
            Field deployment portfolio. Five fictional clients, twelve projects.
          </p>
        </div>
        <div class="hub-foot-fine">
          <DemoPlate />
          <p>
            Cotter &amp; Key is a fictional distributor. Every ticket, order,
            account and dollar figure is synthetic. Default metrics read Project
            10’s verified <code>field.recorded-run.v1</code> bundles (
            <code>236da7c0…</code>, <code>4762b6ed…</code>,{' '}
            <code>27f38100…</code>); standalone clones also carry{' '}
            <code>samples/finops-sample-v1/</code> (ADR 010 §4). Hardware joule
            counters were not sampled in the bundle (
            <code>payload.energy = []</code>); energy figures are parametric
            from recorded active GPU seconds × TDP watts.
          </p>
        </div>
        <nav class="hub-foot-nav" aria-label="Project 9 pages">
          <a href={`overview.html${modeSuffix}`}>Unit economics overview</a>
          <a href={`tokens-latency.html${modeSuffix}`}>Tokens &amp; GPU latency</a>
          <a href={`simulator.html${modeSuffix}`}>ROI &amp; fallback simulator</a>
          <a href={`method.html${modeSuffix}`}>Method &amp; ai-finops verify</a>
        </nav>
      </footer>
    </>
  );
}
