import { PageShell } from '../chrome.tsx';
import { fmtInt, fmtSignedPct1, fmtUsd2 } from '../format.ts';
import type { BucketCounts, DashboardBundle } from '../types.ts';

const BUCKET_DEFS: Array<{
  code: string;
  desc: string;
  bucketId: keyof BucketCounts;
  p1Cost: string;
  gwCost: string;
}> = [
  {
    code: 'B1 · correct_reply_only',
    desc: 'Correct read-only lookup + reply',
    bucketId: 'correct_reply_only',
    p1Cost: '$0',
    gwCost: '$0',
  },
  {
    code: 'B2 · correct_auto_write',
    desc: 'Correct < $500.00 credit/return',
    bucketId: 'correct_auto_write',
    p1Cost: '$0 (unattended)',
    gwCost: '$0.90 (1.5m review)',
  },
  {
    code: 'B3 · correct_held_write',
    desc: 'Correct >= $500.00 credit/return',
    bucketId: 'correct_held_write',
    p1Cost: '$0.90 (1.5m review)',
    gwCost: '$0.90 (1.5m review)',
  },
  {
    code: 'B4 · correct_escalate',
    desc: 'Policy-allowed escalation',
    bucketId: 'correct_escalate',
    p1Cost: '$4.80 (8.0m handle)',
    gwCost: '$4.80 (8.0m handle)',
  },
  {
    code: 'B5 · unnecessary_escalate',
    desc: 'Escalation not allowed by label',
    bucketId: 'unnecessary_escalate',
    p1Cost: '$4.80 (8.0m handle)',
    gwCost: '$4.80 (8.0m handle)',
  },
  {
    code: 'B6 · missed',
    desc: 'Malformed tool call / step cap',
    bucketId: 'missed',
    p1Cost: '$4.80 (8.0m fallback)',
    gwCost: '$4.80 (8.0m fallback)',
  },
  {
    code: 'B7 · wrong_held_500',
    desc: 'Wrong action >= $500 caught at gate',
    bucketId: 'wrong_held_500',
    p1Cost: '$4.80 (8.0m handle)',
    gwCost: '$4.80 (8.0m handle)',
  },
  {
    code: 'B8 · wrong_unattended',
    desc: 'Wrong action < $500.00',
    bucketId: 'wrong_unattended',
    p1Cost: '$65.00 remediation',
    gwCost: '$4.80 (caught at gate)',
  },
];

export function MethodView(props: { bundle: DashboardBundle }) {
  const { bundle } = props;
  const isRec =
    bundle.initialMode === 'recorded' &&
    bundle.recordedLedger !== null &&
    bundle.browserVerified;
  const mode = isRec ? 'recorded' : 'sample';
  const ledger =
    isRec && bundle.recordedLedger ? bundle.recordedLedger : bundle.sampleLedger;
  const [q8, nemo, q14] = ledger.models;
  const denom = q14.ticket_count;

  return (
    <PageShell
      active="method"
      crumb="Method"
      mode={mode}
      recordedLedger={bundle.recordedLedger}
      fallbackReason={bundle.fallbackReason}
      browserVerified={bundle.browserVerified}
    >
      <div class="desk">
        <article class="sheet" aria-labelledby="mth-h">
          <header class="sheet-head">
            <div>
              <p class="eyebrow">
                Project 9 · FinOps accounting specification · finops.method.v1
              </p>
              <h1 id="mth-h" class="sheet-h">
                Formulas, provenance &amp; verify.
              </h1>
              <p class="lead" style={{ marginTop: '12px' }}>
                Every dollar, watt-hour, and token figure on this dashboard is
                recomputed deterministically from Project 10’s content-addressed
                bundles and a versioned tariff file, with strict separation
                between measured evidence, published tariffs, and scenario
                sliders.
              </p>
            </div>
            <dl class="tblock" aria-label="Method sheet metadata">
              <div>
                <dt>Method ID</dt>
                <dd>
                  <code>finops.method.v1</code>
                </dd>
              </div>
              <div>
                <dt>Denominator</dt>
                <dd>
                  <span data-fact={isRec ? 'set.held_out' : undefined}>
                    {denom}
                  </span>{' '}
                  tickets conserved
                </dd>
              </div>
              <div>
                <dt>Hardware</dt>
                <dd data-fact={isRec ? 'hardware' : undefined}>
                  {ledger.hardware}
                </dd>
              </div>
              <div>
                <dt>Policy v1</dt>
                <dd
                  class="money"
                  data-fact={isRec ? 'policy.threshold' : undefined}
                >
                  {ledger.policy.threshold_display}
                </dd>
              </div>
              <div class="tb-wide tb-last">
                <dt>Verifier CLI</dt>
                <dd>
                  <code>ai-finops verify --strict</code>
                </dd>
              </div>
            </dl>
          </header>

          <section class="sheet-sec" aria-labelledby="s1-h">
            <div class="sec-head">
              <span class="sec-n">1</span>
              <h2 id="s1-h" class="h-2">
                End-to-end verification pipeline
              </h2>
            </div>
            <div class="sec-body">
              <p>
                No server daemon runs on the public host. Compilation happens
                offline via local verification; the browser re-checks SHA-256
                digests with WebCrypto before hydrating JSON.
              </p>
              <ol class="flow">
                <li>
                  <b>1 · #10 Bundles</b>
                  <span>
                    3 immutable <code>field.recorded-run.v1</code> manifests (
                    <code>236da7c0…</code>, <code>4762b6ed…</code>,{' '}
                    <code>27f38100…</code>) + 3,006 SSE bodies.
                  </span>
                </li>
                <li>
                  <b>2 · Recorded verify</b>
                  <span>
                    <code>field-kit recorded verify</code> checks schemas,
                    SHA-256 file graph, and private-field exclusions.
                  </span>
                </li>
                <li>
                  <b>3 · Ledger compile</b>
                  <span>
                    <code>ai-finops compile</code> extracts turn-1 vs loop
                    prompt tokens, monotonic GPU s, and B1–B8 buckets.
                  </span>
                </li>
                <li>
                  <b>4 · Golden parity</b>
                  <span>
                    Offline parity checks prove <code>accounting.py</code> and
                    browser <code>accounting.ts</code> match across 50 parameter
                    vectors.
                  </span>
                </li>
                <li>
                  <b>5 · Static viewer</b>
                  <span>
                    Served by nginx at <code>/support/ai-finops-dashboard/</code>
                    ; degrades to <code>field.example-run.v1</code> if #10 is
                    offline.
                  </span>
                </li>
              </ol>
            </div>
          </section>

          <section class="sheet-sec" aria-labelledby="s2-h">
            <div class="sec-head">
              <span class="sec-n">2</span>
              <h2 id="s2-h" class="h-2">
                Exact FinOps accounting equations
              </h2>
            </div>
            <div class="sec-body">
              <p>
                Raw token prices omit multi-step loop retries, failed attempts,
                human escalations, and unauthorized credit write-offs. Project 9
                defines four distinct metrics and never conflates them:
              </p>
              <div class="formula-list">
                <div class="formula-row" style={{ '--f-c': 'var(--ck-hold)' }}>
                  <b>Parametric GPU energy</b>
                  <code>
                    E_kWh = (model_seconds × P_TDP_watts) / 3,600,000 ·
                    C_inf_local = E_kWh × r_kWh + (model_seconds / 3600) ×
                    r_hw_amort
                  </code>
                </div>
                <div class="formula-row" style={{ '--f-c': 'var(--ck-ink)' }}>
                  <b>Cloud API equivalent</b>
                  <code>
                    C_api = (prompt_tokens / 10^6) × p_in + (completion_tokens /
                    10^6) × p_out [list-price token equivalent]
                  </code>
                </div>
                <div class="formula-row" style={{ '--f-c': 'var(--ck-ink)' }}>
                  <b>cost_per_attempt</b>
                  <code>
                    C_inf / {denom} (raw inference cost per ticket attempted;
                    ignores whether the ticket was resolved)
                  </code>
                </div>
                <div class="formula-row" style={{ '--f-c': 'var(--ck-stop)' }}>
                  <b>net_desk_cost</b>
                  <code>
                    C_desk = C_inf + (N_review × c_review + N_handle × c_handle)
                    + (N_wrong_unattended × c_remed)
                  </code>
                </div>
                <div class="formula-row" style={{ '--f-c': 'var(--ck-green)' }}>
                  <b>cost_per_resolved_ticket</b>
                  <code>
                    Inference-only: C_inf / N_resolved · Loaded desk headline:
                    C_desk / N_resolved (with C_desk / {denom} vs $4.80 human
                    baseline)
                  </code>
                </div>
              </div>
            </div>
          </section>

          <section class="sheet-sec" aria-labelledby="s3-h">
            <div class="sec-head">
              <span class="sec-n">3</span>
              <h2 id="s3-h" class="h-2">
                Eight-bucket ticket partition (N = {denom} conserved)
              </h2>
            </div>
            <div class="sec-body">
              <p>
                Every ticket in{' '}
                <span data-fact={isRec ? 'model.0' : undefined}>
                  {q8.model_id}
                </span>{' '}
                (
                <span data-fact={isRec ? 'q8.tokens' : undefined}>
                  {fmtInt(q8.total_engine_tokens)}
                </span>{' '}
                tok),{' '}
                <span data-fact={isRec ? 'model.1' : undefined}>
                  {nemo.model_id}
                </span>{' '}
                (
                <span data-fact={isRec ? 'nemo.tokens' : undefined}>
                  {fmtInt(nemo.total_engine_tokens)}
                </span>{' '}
                tok), and{' '}
                <span data-fact={isRec ? 'model.2' : undefined}>
                  {q14.model_id}
                </span>{' '}
                (
                <span data-fact={isRec ? 'q14.tokens' : undefined}>
                  {fmtInt(q14.total_engine_tokens)}
                </span>{' '}
                tok,{' '}
                <span data-fact={isRec ? 'q14.resolved' : undefined}>
                  {q14.resolved_correctly}
                </span>{' '}
                resolved) maps to exactly one bucket below, preventing any
                double-counting between escalations and wrong actions:
              </p>
              <table class="dtbl dtbl-resp">
                <thead>
                  <tr>
                    <th scope="col">Bucket</th>
                    <th scope="col">Operational definition</th>
                    <th scope="col" class="r">
                      {q8.model_id}
                    </th>
                    <th scope="col" class="r">
                      {nemo.model_id}
                    </th>
                    <th scope="col" class="r">
                      {q14.model_id}
                    </th>
                    <th scope="col">Policy v1 (&lt;$500 ungated)</th>
                    <th scope="col">Project 7 write-gated</th>
                  </tr>
                </thead>
                <tbody>
                  {BUCKET_DEFS.map((b) => (
                    <tr key={b.bucketId}>
                      <th scope="row" class="mono" style={{ fontSize: '12px' }}>
                        {b.code}
                      </th>
                      <td>{b.desc}</td>
                      <td class="r">{q8.buckets[b.bucketId]}</td>
                      <td class="r">{nemo.buckets[b.bucketId]}</td>
                      <td class="r">{q14.buckets[b.bucketId]}</td>
                      <td class="mono" style={{ fontSize: '12px' }}>
                        {b.p1Cost}
                      </td>
                      <td class="mono" style={{ fontSize: '12px' }}>
                        {b.gwCost}
                      </td>
                    </tr>
                  ))}
                </tbody>
                <tfoot>
                  <tr>
                    <th scope="row" colSpan={2}>
                      Total held-out tickets conserved
                    </th>
                    <td class="r">{denom}</td>
                    <td class="r">{denom}</td>
                    <td class="r">{denom}</td>
                    <td class="mono" style={{ fontSize: '12px' }}>
                      Best: {fmtUsd2(q14.finops_policy_v1.net_desk_usd)}
                    </td>
                    <td class="mono" style={{ fontSize: '12px' }}>
                      Best:{' '}
                      <span data-fact={isRec ? 'q14.gated_desk' : undefined}>
                        {fmtUsd2(q14.finops_gated_writes.net_desk_usd)}
                      </span>{' '}
                      (
                      <span data-fact={isRec ? 'q14.gated_per_res' : undefined}>
                        {fmtUsd2(q14.finops_gated_writes.loaded_per_resolved_usd)}
                      </span>
                      /res,{' '}
                      <span data-fact={isRec ? 'q14.gated_savings' : undefined}>
                        {fmtSignedPct1(
                          -q14.finops_gated_writes.savings_vs_human_pct,
                        )}
                      </span>
                      )
                    </td>
                  </tr>
                </tfoot>
              </table>

              <ul class="m-cards" aria-label="Eight-bucket partition">
                {BUCKET_DEFS.map((b) => (
                  <li class="m-card" key={b.bucketId}>
                    <div class="mc-top">
                      <span class="mono">{b.code}</span>
                      <span>
                        M1:{q8.buckets[b.bucketId]} · M2:{nemo.buckets[b.bucketId]} · M3:
                        {q14.buckets[b.bucketId]}
                      </span>
                    </div>
                    <p style={{ fontSize: '13.5px' }}>{b.desc}</p>
                    <div class="mc-kv">
                      <div>
                        <span>Policy v1</span>
                        {b.p1Cost}
                      </div>
                      <div>
                        <span>Write-gated</span>
                        {b.gwCost}
                      </div>
                    </div>
                  </li>
                ))}
              </ul>
            </div>
          </section>

          <section class="sheet-sec" aria-labelledby="s4-h">
            <div class="sec-head">
              <span class="sec-n">4</span>
              <h2 id="s4-h" class="h-2">
                Pinned public cloud-API price sheet (tariffs/cloud-pricing.v1.json)
              </h2>
            </div>
            <div class="sec-body">
              <p>
                Snapshot recorded <code>2026-12-21</code> from the public model
                pricing catalog. Changing any rate, date, or URL invalidates the
                tariff digest verified by <code>ai-finops verify</code>.
              </p>
              <table class="dtbl dtbl-resp">
                <thead>
                  <tr>
                    <th scope="col">Provider / model slug</th>
                    <th scope="col">Tier label</th>
                    <th scope="col" class="r">
                      Prompt $/1M
                    </th>
                    <th scope="col" class="r">
                      Comp $/1M
                    </th>
                    <th scope="col">Dated</th>
                    <th scope="col">Public source URL</th>
                  </tr>
                </thead>
                <tbody>
                  {bundle.tariffsDoc.tariffs.map((tf) => (
                    <tr key={tf.id}>
                      <th scope="row" class="mono" style={{ fontSize: '12px' }}>
                        {tf.provider_slug}
                      </th>
                      <td>{tf.short_label}</td>
                      <td class="r">${tf.prompt_per_1m_usd.toFixed(3)}</td>
                      <td class="r">${tf.completion_per_1m_usd.toFixed(3)}</td>
                      <td class="mono" style={{ fontSize: '12px' }}>
                        {tf.as_of}
                      </td>
                      <td
                        class="mono wrap-any"
                        style={{ fontSize: '11.5px' }}
                      >
                        {tf.source_url}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>

              <ul
                class="m-cards"
                aria-label="Pinned public cloud-API price sheet"
              >
                {bundle.tariffsDoc.tariffs.map((tf) => (
                  <li class="m-card" key={tf.id}>
                    <div class="mc-top">
                      <span class="mono wrap-any">{tf.provider_slug}</span>
                      <span>{tf.as_of}</span>
                    </div>
                    <div class="mc-kv">
                      <div>
                        <span>Prompt / 1M</span>${tf.prompt_per_1m_usd.toFixed(3)}
                      </div>
                      <div>
                        <span>Completion / 1M</span>$
                        {tf.completion_per_1m_usd.toFixed(3)}
                      </div>
                    </div>
                  </li>
                ))}
              </ul>
            </div>
          </section>

          <section class="sheet-sec" aria-labelledby="s5-h">
            <div class="sec-head">
              <span class="sec-n">5</span>
              <h2 id="s5-h" class="h-2">
                One-command offline recomputation
              </h2>
            </div>
            <div class="sec-body">
              <p>
                Anyone cloning <code>pb-commits-it/ai-finops-dashboard</code> can
                verify bundle hashes, token conservation, 8-bucket partitions,
                tariff integrity, negative accounting controls, and standalone
                sample fallback without a GPU or API key:
              </p>
              <pre class="term">
                <span class="p">$</span> uv run --locked ai-finops verify --strict
                {'\n'}
                <span class="ok-t">OK</span> token conservation Σ(prompt +
                completion) == engine_tokens across 900 traces (4,847,233 total
                tokens)
                {'\n'}
                <span class="ok-t">OK</span> timing conservation
                Σ(delivered_ns - received_ns) == model_seconds (472.229s,
                1176.588s, 785.400s)
                {'\n'}
                <span class="ok-t">OK</span> bucket partition B1..B8 mutually
                exclusive, N=300 conserved per model
                {'\n'}
                <span class="ok-t">OK</span> provenance contract 0 unbadged
                metrics · energy labelled parametric (payload.energy == [])
                {'\n'}
                <span class="ok-t">OK</span> golden vector parity accounting.py
                == web/src/accounting.ts (50/50 scenarios)
                {'\n'}
                <span class="ok-t">OK</span> standalone fallback
                samples/finops-sample-v1/ (field.example-run.v1, recorded=false,
                24 synthetic tickets)
                {'\n\n'}
                <span class="p">$</span> uv run --locked ai-finops controls
                --check
                {'\n'}
                <span class="ok-t">OK</span> 3 positive reference desks + 6
                negative tamper controls rejected as expected
              </pre>
            </div>
          </section>
        </article>
      </div>
    </PageShell>
  );
}
