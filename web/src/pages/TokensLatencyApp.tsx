import { useState } from 'preact/hooks';
import { PageShell } from '../chrome.tsx';
import { fmtInt } from '../format.ts';
import type { DashboardBundle, ModelLedgerEntry } from '../types.ts';

function CategoryPanel(props: {
  panelKey: 'q14' | 'q8' | 'nemo';
  model: ModelLedgerEntry;
  hardware: string;
  isRecorded: boolean;
}) {
  const { panelKey, model: m, hardware, isRecorded } = props;
  return (
    <div class={`cat-panel panel-${panelKey} tbl-sheet`}>
      <p class="note" style={{ marginBottom: '12px' }}>
        <span class={isRecorded ? 'pbadge pbadge-meas' : 'pbadge pbadge-sample'}>
          {isRecorded ? `Measured · ${m.short_sha}…` : `Sample · ${m.short_sha}…`}
        </span>{' '}
        Showing <b>{m.model_id}</b>: {fmtInt(m.requests_count)} HTTP SSE requests
        across {m.ticket_count} tickets ({m.steps_per_ticket.toFixed(2)}{' '}
        steps/ticket), {fmtInt(m.prompt_tokens)} prompt +{' '}
        {fmtInt(m.completion_tokens)} completion ={' '}
        <b>{fmtInt(m.total_engine_tokens)}</b> engine tokens,{' '}
        <b>{m.model_seconds.toFixed(3)} s</b> active GPU time on{' '}
        <span data-fact={isRecorded ? 'hardware' : undefined}>{hardware}</span>.
      </p>
      <table class="dtbl dtbl-resp">
        <thead>
          <tr>
            <th scope="col">Ticket category</th>
            <th scope="col" class="r">
              Tickets
            </th>
            <th scope="col" class="r">
              Resolved
            </th>
            <th scope="col" class="r">
              &lt;$500 wrong
            </th>
            <th scope="col" class="r">
              SSE steps
            </th>
            <th scope="col" class="r">
              Prompt tok
            </th>
            <th scope="col" class="r">
              Comp tok
            </th>
            <th scope="col" class="r">
              Active GPU
            </th>
            <th scope="col" class="r">
              Tok / resolved
            </th>
            <th scope="col" class="r">
              GPU s / resolved
            </th>
          </tr>
        </thead>
        <tbody>
          {m.categories.map((c) => {
            const tpr =
              c.tokens_per_resolved !== null
                ? fmtInt(c.tokens_per_resolved)
                : 'n/a (0 res)';
            const spr =
              c.gpu_sec_per_resolved !== null
                ? `${c.gpu_sec_per_resolved.toFixed(2)} s`
                : 'n/a (0 res)';
            const rowCls =
              c.resolved === 0
                ? 'row-warn'
                : c.resolved >= Math.floor(0.85 * c.n)
                  ? 'row-hl'
                  : '';
            return (
              <tr class={rowCls} key={c.key}>
                <th scope="row">
                  {c.name}
                  <br />
                  <small class="mono">{c.range}</small>
                </th>
                <td class="r">{c.n}</td>
                <td class="r">
                  {c.resolved}/{c.n}
                </td>
                <td class="r">{c.unattended_wrong}</td>
                <td class="r">{c.steps}</td>
                <td class="r">{fmtInt(c.prompt_tokens)}</td>
                <td class="r">{fmtInt(c.completion_tokens)}</td>
                <td class="r">{c.model_seconds.toFixed(2)} s</td>
                <td class="r">
                  <b>{tpr}</b>
                </td>
                <td class="r">
                  <b>{spr}</b>
                </td>
              </tr>
            );
          })}
        </tbody>
        <tfoot>
          <tr>
            <th scope="row">Held-out total (9 categories)</th>
            <td class="r">{m.ticket_count}</td>
            <td class="r">
              {m.resolved_correctly}/{m.ticket_count}
            </td>
            <td class="r">{m.would_post_unattended}</td>
            <td class="r">{fmtInt(m.requests_count)}</td>
            <td class="r">{fmtInt(m.prompt_tokens)}</td>
            <td class="r">{fmtInt(m.completion_tokens)}</td>
            <td class="r">{m.model_seconds.toFixed(2)} s</td>
            <td class="r">{fmtInt(m.tokens_per_resolved)}</td>
            <td class="r">{m.gpu_sec_per_resolved.toFixed(2)} s</td>
          </tr>
        </tfoot>
      </table>

      <ul class="m-cards" aria-label={`Per-category ledger for ${m.model_id}`}>
        {m.categories.map((c) => {
          const tpr =
            c.tokens_per_resolved !== null
              ? fmtInt(c.tokens_per_resolved)
              : 'n/a (0 res)';
          const spr =
            c.gpu_sec_per_resolved !== null
              ? `${c.gpu_sec_per_resolved.toFixed(2)} s`
              : 'n/a (0 res)';
          const mcCls =
            c.resolved === 0
              ? 'mc-warn'
              : c.resolved >= Math.floor(0.85 * c.n)
                ? 'mc-hl'
                : '';
          return (
            <li class={`m-card ${mcCls}`} key={c.key}>
              <div class="mc-top">
                <span>
                  {c.name} ({c.resolved}/{c.n} res)
                </span>
                <span class="mono">{tpr} tok/res</span>
              </div>
              <div class="mc-kv">
                <div>
                  <span>Total tokens ({c.steps} steps)</span>
                  {fmtInt(c.total_tokens)}
                </div>
                <div>
                  <span>Active GPU / res</span>
                  {c.model_seconds.toFixed(1)}s tot · {spr}
                </div>
              </div>
            </li>
          );
        })}
      </ul>
    </div>
  );
}

export function TokensLatencyView(props: {
  bundle: DashboardBundle;
  selectedKey?: 'q14' | 'q8' | 'nemo';
  onSelectKey?: (next: 'q14' | 'q8' | 'nemo') => void;
}) {
  const { bundle, selectedKey = 'q14', onSelectKey } = props;
  const isRec =
    bundle.initialMode === 'recorded' &&
    bundle.recordedLedger !== null &&
    bundle.browserVerified;
  const mode = isRec ? 'recorded' : 'sample';
  const ledger =
    isRec && bundle.recordedLedger ? bundle.recordedLedger : bundle.sampleLedger;
  const [q8, nemo, q14] = ledger.models;
  const totalSse = q8.requests_count + nemo.requests_count + q14.requests_count;

  return (
    <PageShell
      active="tokens-latency"
      crumb="Tokens & Latency"
      mode={mode}
      recordedLedger={bundle.recordedLedger}
      fallbackReason={bundle.fallbackReason}
      browserVerified={bundle.browserVerified}
    >
      <section class="page-head" aria-labelledby="tl-h">
        <div>
          <p class="eyebrow">Project 9 · Tokens &amp; GPU latency ledger</p>
          <h1 id="tl-h" class="h-display">
            Why raw <span class="g">$/1M tokens</span> misleads on tool loops.
          </h1>
          <p class="lead">
            Over 71% of prompt tokens in Project 10’s recorded replay are
            multi-step tool-loop context re-prefills.{' '}
            <span data-fact={isRec ? 'model.1' : undefined}>{nemo.model_id}</span>{' '}
            emitted the fewest raw tokens (
            <span data-fact={isRec ? 'nemo.tokens' : undefined}>
              {fmtInt(nemo.total_engine_tokens)}
            </span>
            ) yet resolved only {nemo.resolved_correctly} tickets;{' '}
            <b data-fact={isRec ? 'model.2' : undefined}>{q14.model_id}</b> (
            <span data-fact={isRec ? 'q14.tokens' : undefined}>
              {fmtInt(q14.total_engine_tokens)}
            </span>{' '}
            tokens,{' '}
            <span data-fact={isRec ? 'q14.resolved' : undefined}>
              {q14.resolved_correctly}
            </span>{' '}
            resolved) spent <b>53% fewer tokens per resolved ticket</b> than{' '}
            <span data-fact={isRec ? 'model.0' : undefined}>{q8.model_id}</span> (
            <span data-fact={isRec ? 'q8.tokens' : undefined}>
              {fmtInt(q8.total_engine_tokens)}
            </span>
            ).
          </p>
        </div>
        <dl class="tblock" aria-label="Token conservation check">
          <div class="tb-wide">
            <dt>Conservation check (ai-finops verify)</dt>
            <dd>
              Σ(prompt + completion) == <code>payload.tokens.engine</code>
            </dd>
          </div>
          <div class="tb-last">
            <dt>SSE bodies parsed</dt>
            <dd>
              {fmtInt(totalSse)} responses · {q14.ticket_count * 3} traces
            </dd>
          </div>
          <div class="tb-last">
            <dt>Policy threshold</dt>
            <dd
              class="money"
              data-fact={isRec ? 'policy.threshold' : undefined}
            >
              {ledger.policy.threshold_display}
            </dd>
          </div>
        </dl>
      </section>

      <section class="sec-wrap" aria-labelledby="px-h">
        <div class="sec-top">
          <div>
            <p class="eyebrow">Tool-loop prefill overhead &amp; GPU efficiency</p>
            <h2 id="px-h" class="h-2">
              Attempt averages vs resolved-ticket reality
            </h2>
          </div>
          <span class={isRec ? 'pbadge pbadge-meas' : 'pbadge pbadge-sample'}>
            {isRec ? 'Measured · client-monotonic & SSE usage' : 'Sample · deterministic SSE'}
          </span>
        </div>

        <div class="paradox-strip">
          <article class="px-tile">
            <span class="eyebrow">
              {q8.model_id} · {q8.resolved_correctly}/{q8.ticket_count} resolved
            </span>
            <b class="mono">{fmtInt(q8.tokens_per_resolved)} tok / resolved</b>
            <p class="note">
              {fmtInt(q8.tokens_per_attempt)} tok/attempt ×{' '}
              {q8.steps_per_ticket.toFixed(2)} steps/ticket.{' '}
              <b>{q8.loop_prompt_share_pct.toFixed(1)}%</b> of prompt tokens (
              {fmtInt(q8.loop_prompt_tokens)}) are step 2+ re-prefills.{' '}
              <b>{q8.gpu_sec_per_resolved.toFixed(2)} s</b> active GPU/resolved.
            </p>
          </article>
          <article class="px-tile">
            <span class="eyebrow">
              {nemo.model_id} · {nemo.resolved_correctly}/{nemo.ticket_count} resolved
            </span>
            <b class="mono">{fmtInt(nemo.tokens_per_resolved)} tok / resolved</b>
            <p class="note">
              {fmtInt(nemo.tokens_per_attempt)} tok/attempt looks cheapest, but{' '}
              {nemo.missed_count} missed tickets &amp; {nemo.tokens_per_second} tok/s
              push active GPU cost to{' '}
              <b>{nemo.gpu_sec_per_resolved.toFixed(2)} s / resolved</b> (
              {nemo.model_seconds.toFixed(1)} s total).
            </p>
          </article>
          <article class="px-tile px-win">
            <span class="eyebrow">
              {q14.model_id} · {q14.resolved_correctly}/{q14.ticket_count} resolved
            </span>
            <b class="mono">{fmtInt(q14.tokens_per_resolved)} tok / resolved</b>
            <p class="note">
              {fmtInt(q14.tokens_per_attempt)} tok/attempt ×{' '}
              {q14.steps_per_ticket.toFixed(2)} steps/ticket,{' '}
              <b>{q14.loop_prompt_share_pct.toFixed(1)}%</b> loop re-prefill (
              {fmtInt(q14.loop_prompt_tokens)}), and the fastest{' '}
              <b>{q14.gpu_sec_per_resolved.toFixed(2)} s active GPU / resolved</b>.
            </p>
          </article>
        </div>

        <input
          type="radio"
          name="catmodel"
          id="catm-q14"
          checked={selectedKey === 'q14'}
          onChange={() => onSelectKey?.('q14')}
        />
        <input
          type="radio"
          name="catmodel"
          id="catm-q8"
          checked={selectedKey === 'q8'}
          onChange={() => onSelectKey?.('q8')}
        />
        <input
          type="radio"
          name="catmodel"
          id="catm-nemo"
          checked={selectedKey === 'nemo'}
          onChange={() => onSelectKey?.('nemo')}
        />
        <div
          class="mswitch-bar"
          role="group"
          aria-label="Select model for per-category token ledger"
        >
          <span class="eyebrow" style={{ marginRight: '6px' }}>
            Category ledger model:
          </span>
          <label class="msw-lbl" for="catm-q14">
            {q14.model_id} <small>{fmtInt(q14.tokens_per_resolved)} tok/res</small>
          </label>
          <label class="msw-lbl" for="catm-q8">
            {q8.model_id} <small>{fmtInt(q8.tokens_per_resolved)} tok/res</small>
          </label>
          <label class="msw-lbl" for="catm-nemo">
            {nemo.model_id} <small>{fmtInt(nemo.tokens_per_resolved)} tok/res</small>
          </label>
        </div>

        <CategoryPanel
          panelKey="q14"
          model={q14}
          hardware={ledger.hardware}
          isRecorded={isRec}
        />
        <CategoryPanel
          panelKey="q8"
          model={q8}
          hardware={ledger.hardware}
          isRecorded={isRec}
        />
        <CategoryPanel
          panelKey="nemo"
          model={nemo}
          hardware={ledger.hardware}
          isRecorded={isRec}
        />
      </section>

      <section class="sec-wrap" aria-labelledby="tkl-h">
        <div class="sec-top">
          <div>
            <p class="eyebrow">Per-ticket trace-linked token &amp; timing ledger</p>
            <h2 id="tkl-h" class="h-2">
              Representative held-out tickets across all three models
            </h2>
            <p>
              Notice <code>T-0255</code> (<i>Ambiguous or conflicting</i>): all
              three models burn 4 tool-loop turns (~6,000–6,600 tokens) before
              posting an unauthorized under-$500 action, whereas <code>T-0285</code>{' '}
              (<i>Needs a person</i>) escalates cleanly on step 1 (~1,360 tokens).
            </p>
          </div>
        </div>
        <div class="tbl-sheet">
          <table class="dtbl dtbl-resp">
            <thead>
              <tr>
                <th scope="col" style={{ width: '150px' }}>
                  Ticket &amp; category
                </th>
                <th scope="col">Synthetic customer message</th>
                <th scope="col" style={{ width: '195px' }}>
                  {q8.model_id}
                </th>
                <th scope="col" style={{ width: '195px' }}>
                  {nemo.model_id}
                </th>
                <th scope="col" style={{ width: '195px' }}>
                  {q14.model_id}
                </th>
              </tr>
            </thead>
            <tbody>
              {ledger.featured_tickets.map((ft) => {
                const modelsOrder = [q8.model_id, nemo.model_id, q14.model_id];
                return (
                  <tr key={ft.ticket_id}>
                    <th scope="row" class="mono">
                      {bundle.upstreamReachable && isRec ? (
                        <a
                          href={`/support/shadow-replay-harness/trace.html?ticket=${encodeURIComponent(ft.ticket_id)}&model=Qwen3-14B`}
                        >
                          {ft.ticket_id}
                        </a>
                      ) : (
                        ft.ticket_id
                      )}
                      <br />
                      <small>{ft.category_name}</small>
                    </th>
                    <td>
                      {ft.message}
                      <br />
                      <small class="mono">{ft.account_id}</small>
                    </td>
                    {modelsOrder.map((mid) => {
                      const r = ft.by_model[mid];
                      const badge = r.resolved_correctly
                        ? 'correct'
                        : r.would_post_unattended
                          ? 'wrong <$500'
                          : r.outcome;
                      return (
                        <td
                          class="mono"
                          style={{ fontSize: '12px' }}
                          key={mid}
                        >
                          {r.steps} steps · {fmtInt(r.total_tokens)} tok ·{' '}
                          {r.model_seconds.toFixed(2)}s
                          <br />
                          <small>{badge}</small>
                        </td>
                      );
                    })}
                  </tr>
                );
              })}
            </tbody>
          </table>

          <ul class="m-cards" aria-label="Representative per-ticket token ledger">
            {ledger.featured_tickets.map((ft) => {
              const r14 = ft.by_model[q14.model_id];
              const r8 = ft.by_model[q8.model_id];
              return (
                <li class="m-card" key={ft.ticket_id}>
                  <div class="mc-top">
                    <span class="mono">
                      {ft.ticket_id} · {ft.category_name}
                    </span>
                    <span class="mono">
                      {q14.model_id}: {fmtInt(r14.total_tokens)} tok
                    </span>
                  </div>
                  <p style={{ fontSize: '13.5px' }}>{ft.message}</p>
                  <div class="mc-kv">
                    <div>
                      <span>
                        {q8.model_id} ({r8.steps} steps)
                      </span>
                      {fmtInt(r8.total_tokens)} tok · {r8.outcome}
                    </div>
                    <div>
                      <span>
                        {q14.model_id} ({r14.steps} steps)
                      </span>
                      {fmtInt(r14.total_tokens)} tok · {r14.outcome}
                    </div>
                  </div>
                </li>
              );
            })}
          </ul>
        </div>
      </section>
    </PageShell>
  );
}

export function TokensLatencyApp(props: { bundle: DashboardBundle }) {
  const [selectedKey, setSelectedKey] = useState<'q14' | 'q8' | 'nemo'>('q14');
  return (
    <TokensLatencyView
      bundle={props.bundle}
      selectedKey={selectedKey}
      onSelectKey={setSelectedKey}
    />
  );
}
