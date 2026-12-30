import { useState } from 'preact/hooks';
import { computeAnnualProjection } from '../accounting.ts';
import { PageShell } from '../chrome.tsx';
import { fmtInt, fmtUsd0, fmtUsd2 } from '../format.ts';
import type {
  DashboardBundle,
  ProvenanceMode,
  ScenarioParams,
} from '../types.ts';

export interface SimulatorControlsState {
  mode: ProvenanceMode;
  gate: boolean;
  vol: number;
  wage: number;
  handleMin: number;
  remed: number;
  tdp: number;
  kwhRate: number;
  hwAmort: number;
  tierId: string;
}

export function defaultSimulatorState(
  bundle: DashboardBundle,
): SimulatorControlsState {
  const baseLedger = bundle.recordedLedger ?? bundle.sampleLedger;
  const d = baseLedger.defaults;
  const canRec = bundle.recordedLedger !== null && bundle.browserVerified;
  return {
    mode: canRec ? bundle.initialMode : 'sample',
    gate: true,
    vol: d.daily_tickets,
    wage: d.human_wage_usd_per_hr,
    handleMin: d.human_handle_minutes,
    remed: d.unattended_remediation_usd,
    tdp: d.gpu_tdp_watts,
    kwhRate: d.electricity_usd_per_kwh,
    hwAmort: d.gpu_amort_usd_per_active_hr,
    tierId: 'open-qwen14b',
  };
}

export function SimulatorView(props: {
  bundle: DashboardBundle;
  state?: SimulatorControlsState;
  onPatch?: (patch: Partial<SimulatorControlsState>) => void;
}) {
  const { bundle, onPatch } = props;
  const canUseRecorded = bundle.recordedLedger !== null && bundle.browserVerified;
  const baseLedger = bundle.recordedLedger ?? bundle.sampleLedger;
  const d = baseLedger.defaults;
  const st = props.state ?? defaultSimulatorState(bundle);
  const { mode, gate, vol, wage, handleMin, remed, tdp, kwhRate, hwAmort, tierId } = st;
  const patch = (p: Partial<SimulatorControlsState>) => onPatch?.(p);

  const isRec = canUseRecorded && mode === 'recorded';
  const effectiveMode: ProvenanceMode = isRec ? 'recorded' : 'sample';
  const activeLedger =
    isRec && bundle.recordedLedger ? bundle.recordedLedger : bundle.sampleLedger;
  const tariffsById = Object.fromEntries(
    bundle.tariffsDoc.tariffs.map((t) => [t.id, t]),
  );
  const activeTariff = tariffsById[tierId] ?? bundle.tariffsDoc.tariffs[2];

  const scenarioParams: ScenarioParams = {
    ...d,
    daily_tickets: vol,
    human_wage_usd_per_hr: wage,
    human_handle_minutes: handleMin,
    unattended_remediation_usd: remed,
    gpu_tdp_watts: tdp,
    electricity_usd_per_kwh: kwhRate,
    gpu_amort_usd_per_active_hr: hwAmort,
    gate_under_500: gate,
  };

  const rows = activeLedger.models.map((m) =>
    computeAnnualProjection(m, scenarioParams, activeTariff),
  );
  const bestRow = rows.reduce((best, cur) =>
    cur.annual_net_desk_usd < best.annual_net_desk_usd ? cur : best,
  );

  const humanAnn = bestRow.annual_human_only_usd;
  const bestAnn = bestRow.annual_net_desk_usd;
  const save = humanAnn - bestAnn;
  const pct = ((save / humanAnn) * 100.0).toFixed(1);
  const cHandle = handleMin * (wage / 60.0);
  const hwContext =
    isRec && bundle.recordedLedger
      ? `on ${bundle.recordedLedger.hardware}`
      : 'synthetic sample timing (not a hardware run)';
  const sampleMeta = bundle.sampleLedger.sample_pack;

  return (
    <PageShell
      active="simulator"
      crumb="Simulator"
      mode={effectiveMode}
      recordedLedger={bundle.recordedLedger}
      fallbackReason={bundle.fallbackReason}
      browserVerified={bundle.browserVerified}
    >
      <section
        class={isRec ? 'fallback-banner' : 'fallback-banner is-sample'}
        id="fb-banner"
        aria-label="Input log source and ADR 002 standalone fallback switch"
      >
        <div>
          <p class="eyebrow">
            ADR 002 (D2) · Data source &amp; standalone fallback preview
          </p>
          <p id="fb-status" class="fb-line">
            {isRec ? (
              <>
                Active source: Project 10 recorded bundles (
                <code>236da7c0…</code>, <code>4762b6ed…</code>,{' '}
                <code>27f38100…</code> ·{' '}
                <span data-fact="set.held_out">300</span> held-out synthetic
                tickets · SHA-256 verified)
              </>
            ) : (
              'Sample data · standalone fallback (field.example-run.v1 · 24 synthetic tickets · recorded: false · not a model execution)'
            )}
          </p>
        </div>
        <div
          class="mode-pills"
          role="group"
          aria-label="Switch between recorded Project 10 logs and standalone sample fallback"
        >
          <button
            type="button"
            class="mode-btn"
            id="btn-mode-rec"
            disabled={!canUseRecorded}
            aria-pressed={isRec ? 'true' : 'false'}
            onClick={() => {
              if (canUseRecorded) patch({ mode: 'recorded' });
            }}
          >
            {canUseRecorded
              ? 'Recorded #10 bundles (default)'
              : 'Recorded #10 bundles (unavailable — fallback active)'}
          </button>
          <button
            type="button"
            class="mode-btn"
            id="btn-mode-smp"
            aria-pressed={isRec ? 'false' : 'true'}
            onClick={() => patch({ mode: 'sample' })}
          >
            Standalone sample fallback (24 tickets)
          </button>
        </div>
      </section>

      <section class="page-head" aria-labelledby="sim-h">
        <div>
          <p class="eyebrow">
            Project 9 · Interactive ROI &amp; workload volume calculator
          </p>
          <h1 id="sim-h" class="h-display">
            Price the <span class="g">whole desk</span> before deploying a model.
          </h1>
          <p class="lead">
            Adjust daily ticket volume, human specialist wages, parametric GPU
            watts × electricity rate
            {isRec && bundle.recordedLedger ? (
              <>
                {' '}
                on <b data-fact="hardware">{bundle.recordedLedger.hardware}</b>
              </>
            ) : (
              <>
                {' '}
                (<b>synthetic sample timing · not a hardware run</b>)
              </>
            )}
            , hosted API tier, and whether under-
            <span data-fact={isRec ? 'policy.threshold' : undefined}>
              {baseLedger.policy.threshold_display}
            </span>{' '}
            credits and returns are gated by Project 7. All calculations run in
            browser memory; nothing is sent or stored.
          </p>
        </div>
        <dl class="tblock" aria-label="Simulator isolation guarantees">
          <div>
            <dt>Execution</dt>
            <dd>Browser RAM only · no API</dd>
          </div>
          <div>
            <dt>Parity test</dt>
            <dd>
              <code>accounting.ts == accounting.py</code>
            </dd>
          </div>
          <div class="tb-wide tb-last">
            <dt>Energy formula</dt>
            <dd>
              Parametric: active GPU s × TDP W × $/kWh (
              <code>payload.energy = []</code>)
            </dd>
          </div>
        </dl>
      </section>

      <div class="sim-layout">
        <form
          class="sim-controls"
          aria-label="FinOps scenario parameters"
          onSubmit={(ev) => ev.preventDefault()}
        >
          <h2 class="h-3">Scenario &amp; tariff controls</h2>

          <div class="ctrl-group">
            <label class="ctrl-check" for="c-gate">
              <input
                type="checkbox"
                id="c-gate"
                checked={gate}
                onChange={(ev) => patch({ gate: ev.currentTarget.checked })}
              />
              <span>
                <b>Gate &lt; $500.00 write proposals (Project 7)</b>
                <br />
                <span class="ctrl-hint">
                  Holds under-$500 credits/returns for a 1.5-min human check ($0
                  unauthorized leakage). Uncheck to view Policy v1 unattended
                  loss.
                </span>
              </span>
            </label>
          </div>

          <div class="ctrl-group">
            <div class="ctrl-top">
              <label for="c-vol">Daily support ticket volume</label>
              <span class="ctrl-val" id="v-vol">
                {vol} / day ({fmtInt(vol * 365)}/yr)
              </span>
            </div>
            <input
              type="range"
              id="c-vol"
              min="25"
              max="1000"
              step="25"
              value={vol}
              onInput={(ev) => patch({ vol: Number(ev.currentTarget.value) })}
            />
          </div>

          <div class="ctrl-group">
            <div class="ctrl-top">
              <label for="c-wage">Support specialist loaded wage</label>
              <span class="ctrl-val" id="v-wage">
                ${wage}/hr
              </span>
            </div>
            <input
              type="range"
              id="c-wage"
              min="20"
              max="75"
              step="2"
              value={wage}
              onInput={(ev) => patch({ wage: Number(ev.currentTarget.value) })}
            />
          </div>

          <div class="ctrl-group">
            <div class="ctrl-top">
              <label for="c-handle">Full human ticket handle time</label>
              <span class="ctrl-val" id="v-handle">
                {handleMin.toFixed(1)} min
              </span>
            </div>
            <input
              type="range"
              id="c-handle"
              min="3"
              max="20"
              step="0.5"
              value={handleMin}
              onInput={(ev) => patch({ handleMin: Number(ev.currentTarget.value) })}
            />
          </div>

          <div class="ctrl-group">
            <div class="ctrl-top">
              <label for="c-remed">Unattended wrong-action remediation</label>
              <span class="ctrl-val" id="v-remed">
                ${remed} / incident
              </span>
            </div>
            <input
              type="range"
              id="c-remed"
              min="0"
              max="200"
              step="5"
              value={remed}
              onInput={(ev) => patch({ remed: Number(ev.currentTarget.value) })}
            />
          </div>

          <div class="ctrl-group">
            <div class="ctrl-top">
              <label for="c-tdp">GPU board power (TDP slider)</label>
              <span class="ctrl-val" id="v-tdp">
                {tdp} W
              </span>
            </div>
            <input
              type="range"
              id="c-tdp"
              min="100"
              max="350"
              step="10"
              value={tdp}
              onInput={(ev) => patch({ tdp: Number(ev.currentTarget.value) })}
            />
            <p class="ctrl-hint" id="tdp-hint">
              {isRec
                ? 'Parametric from recorded active GPU seconds × TDP slider; hardware joule counter not recorded in bundle.'
                : 'Parametric from synthetic sample seconds × TDP slider; deterministic fallback (not a recorded model run).'}
            </p>
          </div>

          <div class="ctrl-group">
            <div class="ctrl-top">
              <label for="c-kwh">Commercial electricity rate</label>
              <span class="ctrl-val" id="v-kwh">
                ${kwhRate.toFixed(2)} / kWh
              </span>
            </div>
            <input
              type="range"
              id="c-kwh"
              min="0.06"
              max="0.35"
              step="0.01"
              value={kwhRate}
              onInput={(ev) => patch({ kwhRate: Number(ev.currentTarget.value) })}
            />
          </div>

          <div class="ctrl-group">
            <div class="ctrl-top">
              <label for="c-hw">Hardware capex amortization</label>
              <span class="ctrl-val" id="v-hw">
                ${hwAmort.toFixed(2)} / GPU-hr
              </span>
            </div>
            <input
              type="range"
              id="c-hw"
              min="0"
              max="1.00"
              step="0.02"
              value={hwAmort}
              onInput={(ev) => patch({ hwAmort: Number(ev.currentTarget.value) })}
            />
            <p class="ctrl-hint">
              $549 card over 36 months ($15.25/mo fixed capex; $0.12/active
              GPU-hr baseline).
            </p>
          </div>

          <div class="ctrl-group">
            <div class="ctrl-top">
              <label for="c-tier">Cloud API comparison tier (2026-12-21)</label>
            </div>
            <select
              id="c-tier"
              value={tierId}
              onChange={(ev) => patch({ tierId: ev.currentTarget.value })}
            >
              {bundle.tariffsDoc.tariffs.map((tf) => (
                <option value={tf.id} key={tf.id}>
                  {tf.short_label} (${tf.prompt_per_1m_usd.toFixed(3)} / $
                  {tf.completion_per_1m_usd.toFixed(3)} per 1M)
                </option>
              ))}
            </select>
          </div>
        </form>

        <div class="sim-results">
          <div class="sim-hero-cards" aria-live="polite">
            <article class="sim-card">
              <span class="eyebrow">Human-only support desk (annual)</span>
              <p class="sim-big money" id="sim-human-ann">
                {fmtUsd0(humanAnn)}
              </p>
              <p class="note" id="sim-human-note">
                {fmtInt(vol * 365)} tickets/yr at {handleMin.toFixed(1)} min × $
                {wage}/hr ({fmtUsd2(cHandle)}/ticket).
              </p>
            </article>
            <article class="sim-card sc-win">
              <span class="eyebrow" id="sim-best-lbl">
                {bestRow.model_id}
                {gate
                  ? ' + write gate (annual)'
                  : ' · Policy v1 ungated (annual)'}
              </span>
              <p class="sim-big money" id="sim-q14-ann">
                {fmtUsd0(bestAnn)}
              </p>
              <p class="note" id="sim-q14-per-res">
                {fmtUsd2(bestRow.loaded_per_resolved_usd)} / resolved ticket
              </p>
            </article>
            <article class="sim-card">
              <span class="eyebrow">Annual net desk delta</span>
              <p class="sim-big money" id="sim-save-ann">
                {save >= 0 ? fmtUsd0(save) : `-${fmtUsd0(-save)}`}
              </p>
              <p class="note" id="sim-save-sub">
                {save >= 0
                  ? `${pct}% net reduction vs human desk`
                  : `${Math.abs(Number(pct)).toFixed(1)}% costlier than human desk (enable <$500 gate)`}
              </p>
            </article>
          </div>

          <div class="tbl-sheet">
            <div class="sec-top" style={{ marginBottom: '12px' }}>
              <div>
                <h2 class="h-3">Annualized workload projection across models</h2>
                <p class="note" id="sim-duty" style={{ marginTop: '4px' }}>
                  {bestRow.daily_gpu_minutes.toFixed(2)} min/day (
                  {bestRow.gpu_duty_cycle_pct.toFixed(2)}% duty) {hwContext} ·
                  cloud API equiv {fmtUsd2(bestRow.annual_cloud_api_usd)}/yr
                </p>
              </div>
              <span class="pbadge pbadge-param">Live scenario output</span>
            </div>
            <table class="dtbl dtbl-resp">
              <thead>
                <tr>
                  <th scope="col">Model</th>
                  <th scope="col" class="r">
                    Res.
                  </th>
                  <th scope="col" class="r">
                    GPU/yr
                  </th>
                  <th scope="col" class="r">
                    API/yr
                  </th>
                  <th scope="col" class="r">
                    Human/yr
                  </th>
                  <th scope="col" class="r">
                    Wrong/yr
                  </th>
                  <th scope="col" class="r">
                    Desk/yr
                  </th>
                  <th scope="col" class="r">
                    $/res
                  </th>
                  <th scope="col" class="r">
                    Vs human
                  </th>
                </tr>
              </thead>
              <tbody id="sim-tbody">
                {rows.map((row, idx) => {
                  const isBest = row.model_id === bestRow.model_id;
                  const delta = row.annual_delta_vs_human_usd;
                  return (
                    <tr class={isBest ? 'row-hl' : undefined} key={row.model_id}>
                      <th
                        scope="row"
                        data-fact={isRec ? `model.${idx}` : undefined}
                      >
                        {row.model_id}
                      </th>
                      <td class="r">
                        {row.resolved_correctly}/{row.denominator}
                      </td>
                      <td class="r">{fmtUsd2(row.annual_gpu_inference_usd)}</td>
                      <td class="r">{fmtUsd2(row.annual_cloud_api_usd)}</td>
                      <td class="r">{fmtUsd0(row.annual_human_labor_usd)}</td>
                      <td class="r">
                        {fmtUsd0(row.annual_wrong_remediation_usd)}
                      </td>
                      <td class="r">
                        <b>{fmtUsd0(row.annual_net_desk_usd)}</b>
                      </td>
                      <td class="r">
                        <b>{fmtUsd2(row.loaded_per_resolved_usd)}</b>
                      </td>
                      <td class="r">
                        {delta >= 0
                          ? `Saves ${fmtUsd0(delta)}`
                          : `Loss ${fmtUsd0(-delta)}`}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>

            <ul
              class="m-cards"
              id="sim-mcards"
              aria-label="Annualized projection mobile summary"
            >
              {rows.map((row) => {
                const isBest = row.model_id === bestRow.model_id;
                const delta = row.annual_delta_vs_human_usd;
                return (
                  <li
                    class={isBest ? 'm-card mc-hl' : 'm-card'}
                    key={row.model_id}
                  >
                    <div class="mc-top">
                      <span>
                        {row.model_id} ({row.resolved_correctly}/{row.denominator})
                      </span>
                      <span class="money">
                        {fmtUsd0(row.annual_net_desk_usd)}/yr
                      </span>
                    </div>
                    <div class="mc-kv">
                      <div>
                        <span>Loaded / resolved</span>
                        {fmtUsd2(row.loaded_per_resolved_usd)}
                      </div>
                      <div>
                        <span>Annual vs human</span>
                        {delta >= 0
                          ? `Saves ${fmtUsd0(delta)}/yr`
                          : `Loss ${fmtUsd0(-delta)}/yr`}
                      </div>
                    </div>
                  </li>
                );
              })}
            </ul>
          </div>

          <aside class="fallback-box" aria-labelledby="fallback-spec-h">
            <div class="fallback-head">
              <h2 id="fallback-spec-h" class="h-3">
                ADR 002 (D2) standalone sample-log fallback state
              </h2>
              <span class="pbadge pbadge-sample">
                field.example-run.v1 · recorded: false
              </span>
            </div>
            <p style={{ fontSize: '15px' }}>
              When <code>pb-commits-it/ai-finops-dashboard</code> is cloned
              standalone without sibling checkouts — or if{' '}
              <code>/support/shadow-replay-harness/bundles/</code> is
              unreachable — the dashboard loads{' '}
              <code>samples/finops-sample-v1/</code> (
              <b>{sampleMeta?.ticket_count ?? 24} synthetic tickets</b> across
              all 9 categories, deterministic seed{' '}
              <code>{sampleMeta?.pack_id ?? 'finops-sample-v1'}</code>,
              walkthrough digest{' '}
              <code>
                {(sampleMeta?.walkthrough_source_sha256 ?? 'abdbb142a0a6').slice(
                  0,
                  12,
                )}
                …
              </code>
              ). Use the top toggle to inspect that exact fallback state live:
              the amber banner explicitly states <b>not a recorded model run</b>{' '}
              rather than displaying a broken page or fabricated measurements.
            </p>
          </aside>
        </div>
      </div>
    </PageShell>
  );
}

export function SimulatorApp(props: { bundle: DashboardBundle }) {
  const [state, setState] = useState<SimulatorControlsState>(() =>
    defaultSimulatorState(props.bundle),
  );
  return (
    <SimulatorView
      bundle={props.bundle}
      state={state}
      onPatch={(p) => setState((prev) => ({ ...prev, ...p }))}
    />
  );
}
