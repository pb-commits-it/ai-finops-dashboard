import { roundHalfEven } from './format.ts';
import type {
  AnnualProjection,
  BucketCounts,
  FinopsBatchSummary,
  ModelInputMinimal,
  ScenarioParams,
  TariffEntry,
} from './types.ts';

const BUCKET_KEYS: Array<keyof BucketCounts> = [
  'correct_reply_only',
  'correct_auto_write',
  'correct_held_write',
  'correct_escalate',
  'unnecessary_escalate',
  'missed',
  'wrong_held_500',
  'wrong_unattended',
];

export function validateBucketPartition(
  buckets: BucketCounts,
  denominator: number,
  resolvedCorrectly: number,
  wouldPostUnattended: number,
  missedCount: number,
): void {
  if (denominator <= 0) {
    throw new Error(`Invalid denominator: ${denominator}`);
  }
  let sum = 0;
  for (const k of BUCKET_KEYS) {
    const val = buckets[k];
    if (!Number.isInteger(val) || val < 0) {
      throw new Error(`Invalid bucket count on ${k}: ${String(val)}`);
    }
    sum += val;
  }
  if (sum !== denominator) {
    throw new Error(`Bucket partition sum ${sum} !== ${denominator}`);
  }
  const resSum =
    buckets.correct_reply_only +
    buckets.correct_auto_write +
    buckets.correct_held_write +
    buckets.correct_escalate;
  if (resSum !== resolvedCorrectly) {
    throw new Error(`Resolved sum ${resSum} !== ${resolvedCorrectly}`);
  }
  if (buckets.missed !== missedCount) {
    throw new Error(`Missed bucket ${buckets.missed} !== ${missedCount}`);
  }
  if (buckets.wrong_unattended !== wouldPostUnattended) {
    throw new Error(
      `Wrong unattended bucket ${buckets.wrong_unattended} !== ${wouldPostUnattended}`,
    );
  }
}

export function computeFinopsSummary(
  modelEntry: ModelInputMinimal,
  params: ScenarioParams,
  gateUnder500: boolean,
): FinopsBatchSummary {
  const denom = modelEntry.ticket_count ?? 300;
  const nRes = modelEntry.resolved_correctly;
  if (nRes <= 0) {
    throw new Error('resolved_correctly must be > 0');
  }
  const b = modelEntry.buckets;
  validateBucketPartition(
    b,
    denom,
    nRes,
    modelEntry.would_post_unattended,
    modelEntry.missed_count,
  );

  const wPerMin = params.human_wage_usd_per_hr / 60.0;
  const cHandle = params.human_handle_minutes * wPerMin;
  const cReview = params.approval_review_minutes * wPerMin;
  const cRemed = params.unattended_remediation_usd;

  const modelSec = modelEntry.model_seconds;
  const kwh = (modelSec * params.gpu_tdp_watts) / 3_600_000.0;
  const wh = kwh * 1000.0;
  const cElec = kwh * params.electricity_usd_per_kwh;
  const cHw = (modelSec / 3600.0) * params.gpu_amort_usd_per_active_hr;
  const cInf = cElec + cHw;

  const baseHandles =
    b.correct_escalate + b.unnecessary_escalate + b.missed + b.wrong_held_500;
  const reviewCount = gateUnder500
    ? b.correct_held_write + b.correct_auto_write
    : b.correct_held_write;
  const handleCount = gateUnder500
    ? baseHandles + b.wrong_unattended
    : baseHandles;
  const unattCount = gateUnder500 ? 0 : b.wrong_unattended;

  const cLabor = reviewCount * cReview + handleCount * cHandle;
  const cWrong = unattCount * cRemed;
  const netDesk = cInf + cLabor + cWrong;
  const humanOnly = denom * cHandle;

  return {
    gate_under_500: gateUnder500,
    batch_wh: roundHalfEven(wh, 2),
    batch_kwh: roundHalfEven(kwh, 5),
    electricity_usd: roundHalfEven(cElec, 4),
    hardware_amort_usd: roundHalfEven(cHw, 4),
    inference_usd: roundHalfEven(cInf, 4),
    inference_per_attempt_usd: roundHalfEven(cInf / denom, 6),
    inference_per_resolved_usd: roundHalfEven(cInf / nRes, 6),
    human_review_count: reviewCount,
    human_handle_count: handleCount,
    human_labor_usd: roundHalfEven(cLabor, 2),
    unattended_wrong_count: unattCount,
    wrong_remediation_usd: roundHalfEven(cWrong, 2),
    net_desk_usd: roundHalfEven(netDesk, 2),
    desk_per_attempt_usd: roundHalfEven(netDesk / denom, 2),
    loaded_per_resolved_usd: roundHalfEven(netDesk / nRes, 2),
    human_only_batch_usd: roundHalfEven(humanOnly, 2),
    human_only_per_ticket_usd: roundHalfEven(cHandle, 2),
    savings_vs_human_usd: roundHalfEven(humanOnly - netDesk, 2),
    savings_vs_human_pct: roundHalfEven(
      ((humanOnly - netDesk) / humanOnly) * 100.0,
      1,
    ),
  };
}

export function computeAnnualProjection(
  modelEntry: ModelInputMinimal,
  params: ScenarioParams,
  tariff: TariffEntry,
): AnnualProjection {
  const vol = params.daily_tickets;
  const days = params.operating_days_per_year ?? 365;
  const annTickets = vol * days;
  const denom = modelEntry.ticket_count ?? 300;
  const scale = annTickets / denom;
  const gate = Boolean(params.gate_under_500);
  const b = modelEntry.buckets;
  validateBucketPartition(
    b,
    denom,
    modelEntry.resolved_correctly,
    modelEntry.would_post_unattended,
    modelEntry.missed_count,
  );

  const wage = params.human_wage_usd_per_hr;
  const cHandle = params.human_handle_minutes * (wage / 60.0);
  const cReview = (params.approval_review_minutes ?? 1.5) * (wage / 60.0);
  const remed = params.unattended_remediation_usd;
  const modelSec = modelEntry.model_seconds;
  const kwh = (modelSec * params.gpu_tdp_watts) / 3_600_000.0;
  const cInf =
    kwh * params.electricity_usd_per_kwh +
    (modelSec / 3600.0) * params.gpu_amort_usd_per_active_hr;
  const cApi =
    (modelEntry.prompt_tokens / 1e6) * tariff.prompt_per_1m_usd +
    (modelEntry.completion_tokens / 1e6) * tariff.completion_per_1m_usd;

  const baseH =
    b.correct_escalate + b.unnecessary_escalate + b.missed + b.wrong_held_500;
  const revN = gate
    ? b.correct_held_write + b.correct_auto_write
    : b.correct_held_write;
  const hanN = gate ? baseH + b.wrong_unattended : baseH;
  const unaN = gate ? 0 : b.wrong_unattended;
  const cLabor = revN * cReview + hanN * cHandle;
  const cWrong = unaN * remed;
  const batchDesk = cInf + cLabor + cWrong;
  const humanAnn = annTickets * cHandle;
  const annDesk = batchDesk * scale;
  const gpuMinDay = (modelSec * (vol / denom)) / 60.0;

  return {
    model_id: modelEntry.model_id,
    denominator: denom,
    resolved_correctly: modelEntry.resolved_correctly,
    annual_tickets: roundHalfEven(annTickets, 2),
    annual_human_only_usd: roundHalfEven(humanAnn, 6),
    annual_gpu_inference_usd: roundHalfEven(cInf * scale, 6),
    annual_cloud_api_usd: roundHalfEven(cApi * scale, 6),
    annual_human_labor_usd: roundHalfEven(cLabor * scale, 6),
    annual_wrong_remediation_usd: roundHalfEven(cWrong * scale, 6),
    annual_net_desk_usd: roundHalfEven(annDesk, 6),
    loaded_per_resolved_usd: roundHalfEven(
      batchDesk / modelEntry.resolved_correctly,
      6,
    ),
    annual_delta_vs_human_usd: roundHalfEven(humanAnn - annDesk, 6),
    daily_gpu_minutes: roundHalfEven(gpuMinDay, 6),
    gpu_duty_cycle_pct: roundHalfEven((gpuMinDay / 1440.0) * 100.0, 6),
  };
}
