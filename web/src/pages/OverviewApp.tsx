import { PageShell } from '../chrome.tsx';
import {
  fmtInt,
  fmtSignedPct1,
  fmtUsd2,
  fmtUsd4,
  fmtUsd6,
} from '../format.ts';
import type { DashboardBundle, ModelLedgerEntry } from '../types.ts';

function ModelEconCard(props: {
  model: ModelLedgerEntry;
  cls: string;
  idx: number;
  tagline: string;
  thresholdDisplay: string;
  isRecorded: boolean;
}) {
  const { model: m, cls, idx, tagline, thresholdDisplay, isRecorded } = props;
  const p1 = m.finops_policy_v1;
  const gw = m.finops_gated_writes;
  const tot = p1.net_desk_usd;
  const wInf = Math.max(1.5, Number(((p1.inference_usd / tot) * 100.0).toFixed(1)));
  const wLab = Number(((p1.human_labor_usd / tot) * 100.0).toFixed(1));
  const wWrg = Math.max(0.0, Number((100.0 - wInf - wLab).toFixed(1)));
  const savingsLabel = fmtSignedPct1(-gw.savings_vs_human_pct);

  return (
    <article class={`econ-card ${cls}`}>
      <div class="ec-head">
        <div>
          <h3 class="ec-model" data-fact={isRecorded ? `model.${idx}` : undefined}>
            {m.model_id}
          </h3>
          <span class="ec-sha">
            Bundle SHA <code>{m.short_sha}…</code> · {tagline}
          </span>
        </div>
        <span class="pbadge pbadge-meas">
          {m.resolved_correctly}/{m.ticket_count} resolved
        </span>
      </div>

      <div class="ec-kpis">
        <div class="ec-kpi ec-kpi-loss">
          <p class="ec-kpi-lbl">
            Policy v1 (&lt;{' '}
            <span data-fact={isRecorded ? 'policy.threshold' : undefined}>
              {thresholdDisplay}
            </span>{' '}
            ungated)
          </p>
          <p class="ec-kpi-val money">{fmtUsd2(p1.loaded_per_resolved_usd)}</p>
          <p class="ec-kpi-sub">
            per resolved · batch <b>{fmtUsd2(p1.net_desk_usd)}</b>
          </p>
        </div>
        <div class="ec-kpi ec-kpi-gated">
          <p class="ec-kpi-lbl">Project 7 write-gated</p>
          <p class="ec-kpi-val money">{fmtUsd2(gw.loaded_per_resolved_usd)}</p>
          <p class="ec-kpi-sub">
            per resolved · batch <b>{fmtUsd2(gw.net_desk_usd)}</b> ({savingsLabel})
          </p>
        </div>
      </div>

      <div class="stack-box">
        <div class="stack-lbl">
          <span>Ungated {m.ticket_count}-ticket cost split</span>
          <span class="money">{fmtUsd2(p1.net_desk_usd)} total</span>
        </div>
        <div
          class="stack-bar"
          role="img"
          aria-label={`Cost split: inference ${fmtUsd4(p1.inference_usd)}, human labor ${fmtUsd2(p1.human_labor_usd)}, wrong-action remediation ${fmtUsd2(p1.wrong_remediation_usd)}`}
        >
          <span class="sb-inf" style={{ width: `${wInf}%` }} />
          <span class="sb-lab" style={{ width: `${wLab}%` }} />
          <span class="sb-wrg" style={{ width: `${wWrg}%` }} />
        </div>
        <div class="stack-legend">
          <span>
            <i style={{ background: 'var(--ck-green)' }} />
            GPU {fmtUsd2(p1.inference_usd)}
          </span>
          <span>
            <i style={{ background: 'var(--ck-hold)' }} />
            Human {fmtUsd2(p1.human_labor_usd)}
          </span>
          <span>
            <i style={{ background: 'var(--ck-stop)' }} />
            Wrong-action {fmtUsd2(p1.wrong_remediation_usd)}
          </span>
        </div>
      </div>

      <dl class="ec-rows">
        <div>
          <dt>Engine tokens ({isRecorded ? 'measured' : 'sample'})</dt>
          <dd>
            {fmtInt(m.total_engine_tokens)} ({fmtInt(m.tokens_per_resolved)}/resolved)
          </dd>
        </div>
        <div>
          <dt>Active GPU time · peak VRAM</dt>
          <dd>
            {m.model_seconds.toFixed(1)} s ·{' '}
            {m.peak_vram_mib !== null ? `${fmtInt(m.peak_vram_mib)} MiB` : 'sample'}
          </dd>
        </div>
        <div>
          <dt>Parametric GPU energy (250 W)</dt>
          <dd>
            {p1.batch_wh.toFixed(2)} Wh ({fmtUsd4(p1.electricity_usd)} elec)
          </dd>
        </div>
        <div>
          <dt>Human escalations + missed</dt>
          <dd>
            {m.handed_to_person} esc · {m.missed_count} missed
          </dd>
        </div>
        <div>
          <dt>Unattended &lt;$500 wrong actions</dt>
          <dd>
            {m.would_post_unattended} ({fmtUsd2(m.unattended_proposed_credit_usd)}{' '}
            proposed credits)
          </dd>
        </div>
      </dl>
    </article>
  );
}

export function OverviewView(props: { bundle: DashboardBundle }) {
  const { bundle } = props;
  const isRec =
    bundle.initialMode === 'recorded' &&
    bundle.recordedLedger !== null &&
    bundle.browserVerified;
  const mode = isRec ? 'recorded' : 'sample';
  const ledger =
    isRec && bundle.recordedLedger ? bundle.recordedLedger : bundle.sampleLedger;
  const [m0, m1, m2] = ledger.models;
  const d = ledger.defaults;
  const localInf = m2.finops_policy_v1.inference_usd;
  const humanBatch = m2.finops_gated_writes.human_only_batch_usd;
  const modeSuffix = isRec ? '' : '?mode=sample';

  return (
    <PageShell
      active="overview"
      crumb="Overview"
      mode={mode}
      recordedLedger={bundle.recordedLedger}
      fallbackReason={bundle.fallbackReason}
      browserVerified={bundle.browserVerified}
    >
      <section class="rep" aria-labelledby="ov-h">
        <div class="rep-title">
          <p class="eyebrow">Project 9 · AI FinOps &amp; ROI · Unit economics sheet</p>
          <h1 id="ov-h" class="h-display">
            Cost per <span class="g">resolved</span> ticket, not per million tokens.
          </h1>
          <p class="lead">
            Across{' '}
            <span data-fact={isRec ? 'set.held_out' : undefined}>
              {m2.ticket_count}
            </span>{' '}
            held-out synthetic tickets{' '}
            {isRec ? (
              <>
                recorded in Project 10 on{' '}
                <b data-fact="hardware">{ledger.hardware}</b>
              </>
            ) : (
              <>in the standalone sample pack</>
            )}
            , raw GPU electricity and amortization cost <b>$0.02 to $0.05</b> for
            the entire batch — yet unattended under-
            <span data-fact={isRec ? 'policy.threshold' : undefined}>
              {ledger.policy.threshold_display}
            </span>{' '}
            wrong actions cost <b>$1,950 to $5,265</b> unless write proposals pass
            Project 7’s approval gate.
          </p>
          <div class="rep-cta">
            <a class="btn btn-ink" href={`simulator.html${modeSuffix}`}>
              Open ROI &amp; volume simulator
            </a>
            <a class="btn" href={`tokens-latency.html${modeSuffix}`}>
              Inspect token ledger
            </a>
            <a class="btn" href={`method.html${modeSuffix}`}>
              Accounting formulas
            </a>
          </div>
          <p class="note">
            Human-only support desk baseline: {m2.ticket_count} tickets × 8.0 min
            at $36.00/hr = <b>{fmtUsd2(humanBatch)}</b> ($4.80/ticket). Best model
            + Project 7 write gating reaches{' '}
            <b data-fact={isRec ? 'q14.gated_desk' : undefined}>
              {fmtUsd2(m2.finops_gated_writes.net_desk_usd)}
            </b>{' '}
            (
            <span data-fact={isRec ? 'q14.gated_per_res' : undefined}>
              {fmtUsd2(m2.finops_gated_writes.loaded_per_resolved_usd)}
            </span>
            /resolved,{' '}
            <span data-fact={isRec ? 'q14.gated_savings' : undefined}>
              {fmtSignedPct1(-m2.finops_gated_writes.savings_vs_human_pct)}
            </span>
            ).
          </p>
        </div>
        <div class="rep-block">
          <dl class="tblock" aria-label="FinOps baseline contract">
            <div class="tb-wide">
              <dt>Default inputs (ADR 002 · D2)</dt>
              <dd>
                Project 10 verified bundles · <code>236da7c0…</code> ·{' '}
                <code>4762b6ed…</code> · <code>27f38100…</code>
              </dd>
            </div>
            <div>
              <dt>Hardware (measured run)</dt>
              <dd data-fact={isRec ? 'hardware' : undefined}>{ledger.hardware}</dd>
            </div>
            <div>
              <dt>Policy threshold</dt>
              <dd>
                v1 ·{' '}
                <span
                  class="money"
                  data-fact={isRec ? 'policy.threshold' : undefined}
                >
                  {ledger.policy.threshold_display}
                </span>
                + held
              </dd>
            </div>
            <div class="tb-wide">
              <dt>Energy honesty rule (payload.energy = [])</dt>
              <dd>
                Parametric from recorded active GPU seconds × {d.gpu_tdp_watts} W
                TDP × ${d.electricity_usd_per_kwh.toFixed(2)}/kWh; hardware joule
                counter not recorded in bundle
              </dd>
            </div>
            <div class="tb-last">
              <dt>Desk scenario defaults</dt>
              <dd>
                ${d.human_wage_usd_per_hr.toFixed(0)}/hr ·{' '}
                {d.human_handle_minutes.toFixed(0)}m handle ·{' '}
                {d.approval_review_minutes.toFixed(1)}m review
              </dd>
            </div>
            <div class="tb-last">
              <dt>Unattended wrong-action</dt>
              <dd>${d.unattended_remediation_usd.toFixed(2)}/incident remediation</dd>
            </div>
          </dl>
          <p class="tblock-cap">
            Static browser dashboard: zero VPS daemon, zero live model calls,
            SHA-256 verified inputs.
          </p>
        </div>
      </section>

      <section class="sec-wrap" aria-labelledby="econ-h">
        <div class="sec-top">
          <div>
            <p class="eyebrow">Measured outcomes + scenario labor &amp; remediation</p>
            <h2 id="econ-h" class="h-2">
              Three open-weights models decomposed by resolved ticket
            </h2>
            <p>
              Each card contrasts <b>Policy v1</b> (credits and returns below
              $500.00 post unattended) against <b>Project 7 Write-Gated</b> (all
              credit/return proposals held for a 1.5-minute specialist check,
              preventing unauthorized ledger leakage).
            </p>
          </div>
          <span class="pbadge pbadge-tariff">
            Human-only {m2.ticket_count}-ticket desk: {fmtUsd2(humanBatch)} ($4.80/ticket)
          </span>
        </div>
        <div class="econ-grid">
          <ModelEconCard
            model={m0}
            cls="ec-bad"
            idx={0}
            tagline="Fastest raw tok/s, worst desk loss ungated"
            thresholdDisplay={ledger.policy.threshold_display}
            isRecorded={isRec}
          />
          <ModelEconCard
            model={m1}
            cls="ec-mid"
            idx={1}
            tagline="Fewest raw tokens, high missed-ticket count"
            thresholdDisplay={ledger.policy.threshold_display}
            isRecorded={isRec}
          />
          <ModelEconCard
            model={m2}
            cls="ec-win"
            idx={2}
            tagline="Lowest cost per resolved ticket"
            thresholdDisplay={ledger.policy.threshold_display}
            isRecorded={isRec}
          />
        </div>
      </section>

      <section class="sec-wrap" aria-labelledby="cloud-h">
        <div class="sec-top">
          <div>
            <p class="eyebrow">List-price token equivalents · pinned schedule 2026-12-21</p>
            <h2 id="cloud-h" class="h-2">
              Local <span data-fact={isRec ? 'hardware' : undefined}>{ledger.hardware}</span>{' '}
              vs hosted API tariffs on {m2.model_id}’s token volume
            </h2>
            <p>
              Priced over {m2.model_id}’s exact {m2.ticket_count}-ticket token
              ledger (
              <b data-fact={isRec ? 'q14.prompt' : undefined}>
                {fmtInt(m2.prompt_tokens)}
              </b>{' '}
              prompt +{' '}
              <b data-fact={isRec ? 'q14.comp' : undefined}>
                {fmtInt(m2.completion_tokens)}
              </b>{' '}
              completion ={' '}
              <b data-fact={isRec ? 'q14.tokens' : undefined}>
                {fmtInt(m2.total_engine_tokens)}
              </b>{' '}
              engine tokens). Cloud rows report <b>list-price token equivalents</b>{' '}
              only; external cloud models were not run against Cotter &amp; Key’s
              held-out bank.
            </p>
          </div>
          <a class="link-arrow" href={`method.html${modeSuffix}`}>
            See full tariff table &amp; URLs
          </a>
        </div>
        <div class="tbl-sheet">
          <table class="dtbl dtbl-resp">
            <thead>
              <tr>
                <th scope="col">Execution tier &amp; provenance</th>
                <th scope="col">Rate schedule</th>
                <th scope="col" class="r">
                  {m2.ticket_count}-ticket inference
                </th>
                <th scope="col" class="r">
                  Inference / resolved ({m2.resolved_correctly})
                </th>
                <th scope="col" class="r">
                  Multiple vs local
                </th>
                <th scope="col" class="r">
                  Gated net desk ({m2.ticket_count})
                </th>
              </tr>
            </thead>
            <tbody>
              <tr class="row-hl">
                <th scope="row">
                  Local self-hosted ·{' '}
                  <span data-fact={isRec ? 'model.2' : undefined}>{m2.model_id}</span>
                  <br />
                  <small class="mono">
                    {ledger.hardware} · Q4_K_M ·{' '}
                    {m2.finops_policy_v1.batch_wh.toFixed(2)} Wh parametric
                  </small>
                </th>
                <td>
                  <span class="pbadge pbadge-param">
                    250 W × $0.14/kWh + $0.12/hr
                  </span>
                </td>
                <td class="r">{fmtUsd4(localInf)}</td>
                <td class="r">
                  {fmtUsd6(m2.finops_policy_v1.inference_per_resolved_usd)}
                </td>
                <td class="r">1.0× (baseline)</td>
                <td class="r">
                  <b>{fmtUsd2(m2.finops_gated_writes.net_desk_usd)}</b> (
                  {fmtUsd2(m2.finops_gated_writes.loaded_per_resolved_usd)}/res)
                </td>
              </tr>
              {bundle.tariffsDoc.tariffs.map((tf) => {
                const eq = m2.api_equivalents[tf.id];
                const mult = eq.batch_usd / localInf;
                const gatedApi =
                  eq.batch_usd + m2.finops_gated_writes.human_labor_usd;
                const gatedPerRes = gatedApi / m2.resolved_correctly;
                return (
                  <tr key={tf.id}>
                    <th scope="row">
                      {tf.label}
                      <br />
                      <small class="mono wrap-any">
                        {tf.source_url} · {tf.as_of}
                      </small>
                    </th>
                    <td>
                      <span class="pbadge pbadge-tariff">
                        ${tf.prompt_per_1m_usd.toFixed(3)} in / $
                        {tf.completion_per_1m_usd.toFixed(3)} out
                      </span>
                    </td>
                    <td class="r">{fmtUsd4(eq.batch_usd)}</td>
                    <td class="r">{fmtUsd6(eq.per_resolved_usd)}</td>
                    <td class="r">{mult.toFixed(1)}×</td>
                    <td class="r">
                      {fmtUsd2(gatedApi)} ({fmtUsd2(gatedPerRes)}/res)
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>

          <ul class="m-cards" aria-label="Cloud API tariff comparison">
            <li class="m-card mc-hl">
              <div class="mc-top">
                <span>Local {m2.model_id} ({ledger.hardware})</span>
                <span class="money">{fmtUsd4(localInf)}</span>
              </div>
              <div class="mc-kv">
                <div>
                  <span>Per resolved (inf)</span>
                  {fmtUsd6(m2.finops_policy_v1.inference_per_resolved_usd)} (1.0×)
                </div>
                <div>
                  <span>Gated net desk</span>
                  {fmtUsd2(m2.finops_gated_writes.net_desk_usd)} (
                  {fmtUsd2(m2.finops_gated_writes.loaded_per_resolved_usd)}/res)
                </div>
              </div>
            </li>
            {bundle.tariffsDoc.tariffs.map((tf) => {
              const eq = m2.api_equivalents[tf.id];
              const mult = eq.batch_usd / localInf;
              const gatedApi =
                eq.batch_usd + m2.finops_gated_writes.human_labor_usd;
              return (
                <li class="m-card" key={tf.id}>
                  <div class="mc-top">
                    <span class="wrap-any">{tf.short_label}</span>
                    <span class="money">{fmtUsd4(eq.batch_usd)}</span>
                  </div>
                  <div class="mc-kv">
                    <div>
                      <span>Tariff ({tf.as_of})</span>$
                      {tf.prompt_per_1m_usd.toFixed(3)} / $
                      {tf.completion_per_1m_usd.toFixed(3)}
                    </div>
                    <div>
                      <span>Vs local GPU</span>
                      {mult.toFixed(1)}× · desk {fmtUsd2(gatedApi)}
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
