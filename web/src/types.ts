export type PageId = 'overview' | 'tokens-latency' | 'simulator' | 'method';
export type ProvenanceMode = 'recorded' | 'sample';

export interface BucketCounts {
  correct_reply_only: number;
  correct_auto_write: number;
  correct_held_write: number;
  correct_escalate: number;
  unnecessary_escalate: number;
  missed: number;
  wrong_held_500: number;
  wrong_unattended: number;
}

export interface ScenarioParams {
  daily_tickets: number;
  operating_days_per_year: number;
  human_wage_usd_per_hr: number;
  human_handle_minutes: number;
  approval_review_minutes: number;
  unattended_remediation_usd: number;
  gpu_tdp_watts: number;
  electricity_usd_per_kwh: number;
  gpu_capex_usd: number;
  gpu_amortization_months: number;
  gpu_amort_usd_per_active_hr: number;
  gate_under_500: boolean;
}

export interface TariffEntry {
  id: string;
  label: string;
  short_label: string;
  provider_slug: string;
  tier: string;
  prompt_per_1m_usd: number;
  completion_per_1m_usd: number;
  as_of: string;
  source_url: string;
  provenance: string;
  counterfactual_kind: string;
}

export interface TariffsDoc {
  schema: string;
  as_of: string;
  source_url: string;
  counterfactual_kind: string;
  hardware_reference: {
    label: string;
    tdp_watts: number;
    provenance: string;
  };
  tariffs: TariffEntry[];
}

export interface FinopsBatchSummary {
  gate_under_500: boolean;
  batch_wh: number;
  batch_kwh: number;
  electricity_usd: number;
  hardware_amort_usd: number;
  inference_usd: number;
  inference_per_attempt_usd: number;
  inference_per_resolved_usd: number;
  human_review_count: number;
  human_handle_count: number;
  human_labor_usd: number;
  unattended_wrong_count: number;
  wrong_remediation_usd: number;
  net_desk_usd: number;
  desk_per_attempt_usd: number;
  loaded_per_resolved_usd: number;
  human_only_batch_usd: number;
  human_only_per_ticket_usd: number;
  savings_vs_human_usd: number;
  savings_vs_human_pct: number;
}

export interface AnnualProjection {
  model_id: string;
  denominator: number;
  resolved_correctly: number;
  annual_tickets: number;
  annual_human_only_usd: number;
  annual_gpu_inference_usd: number;
  annual_cloud_api_usd: number;
  annual_human_labor_usd: number;
  annual_wrong_remediation_usd: number;
  annual_net_desk_usd: number;
  loaded_per_resolved_usd: number;
  annual_delta_vs_human_usd: number;
  daily_gpu_minutes: number;
  gpu_duty_cycle_pct: number;
}

export interface CategoryLedgerRow {
  key: string;
  name: string;
  range: string;
  n: number;
  resolved: number;
  escalated_total: number;
  wrong_action: number;
  unattended_wrong: number;
  missed: number;
  steps: number;
  prompt_tokens: number;
  completion_tokens: number;
  total_tokens: number;
  model_seconds: number;
  tokens_per_resolved: number | null;
  gpu_sec_per_resolved: number | null;
}

export interface ModelInputMinimal {
  model_id: string;
  ticket_count?: number;
  prompt_tokens: number;
  completion_tokens: number;
  total_engine_tokens: number;
  model_seconds: number;
  resolved_correctly: number;
  would_post_unattended: number;
  missed_count: number;
  energy_recorded?: Array<Record<string, unknown>>;
  buckets: BucketCounts;
}

export interface ModelLedgerEntry extends ModelInputMinimal {
  manifest_sha256: string;
  short_sha: string;
  recorded_at: string | null;
  quantization: string | null;
  engine_build: string;
  context_limit: number | null;
  output_limit: number | null;
  peak_vram_mib: number | null;
  peak_vram_bytes: number | null;
  ticket_count: number;
  requests_count: number;
  steps_per_ticket: number;
  step1_prompt_tokens: number;
  loop_prompt_tokens: number;
  loop_prompt_share_pct: number;
  prompt_share_pct: number;
  wall_seconds: number;
  overhead_seconds: number;
  tokens_per_second: number;
  resolved_rate_pct: number;
  unresolved_count: number;
  handed_to_person: number;
  wrong_action: number;
  would_wait_for_person: number;
  unattended_proposed_credit_usd: number;
  unattended_proposed_return_count: number;
  tokens_per_attempt: number;
  tokens_per_resolved: number;
  gpu_sec_per_attempt: number;
  gpu_sec_per_resolved: number;
  api_equivalents: Record<
    string,
    { batch_usd: number; per_attempt_usd: number; per_resolved_usd: number }
  >;
  categories: CategoryLedgerRow[];
  finops_policy_v1: FinopsBatchSummary;
  finops_gated_writes: FinopsBatchSummary;
}

export interface FeaturedTicketRow {
  ticket_id: string;
  category: string;
  category_name: string;
  account_id: string;
  message: string;
  by_model: Record<
    string,
    {
      steps: number;
      prompt_tokens: number;
      completion_tokens: number;
      total_tokens: number;
      model_seconds: number;
      outcome: string;
      bucket: string;
      resolved_correctly: boolean;
      would_post_unattended: boolean;
    }
  >;
}

export interface FinopsLedgerDoc {
  schema: string;
  method: string;
  ledger_kind: 'recorded_projection' | 'standalone_sample';
  recorded: boolean;
  synthetic: boolean;
  fictional_client: boolean;
  banner_label: string;
  project: {
    number: number;
    slug: string;
    repo: string;
    route: string;
    client: string;
    engagement: string;
  };
  hardware: string;
  policy: {
    id: string;
    sha256: string;
    threshold_cents: number;
    threshold_display: string;
  };
  upstream_p10: {
    repo: string;
    inspected_head_commit: string;
    bundle_source_commit: string;
    comparison_sha256: string;
    fixture_manifest_sha256: string;
    walkthrough_manifest_sha256: string;
    held_out_tickets: number;
    dev_tickets: number;
    total_tickets: number;
    public_seed: string;
  } | null;
  sample_pack: {
    pack_id: string;
    envelope_schema: string;
    walkthrough_source_sha256: string;
    ticket_count: number;
  } | null;
  tariffs_sha256: string;
  defaults: ScenarioParams;
  models: ModelLedgerEntry[];
  featured_tickets: FeaturedTicketRow[];
}

export interface SourcesDoc {
  schema: string;
  upstream_repo: string;
  inspected_head_commit: string;
  bundle_source_commit: string;
  comparison_sha256: string;
  fixture_manifest_sha256: string;
  policy_sha256: string;
  walkthrough_manifest_sha256: string;
  public_base_url: string;
  subject_bundles: Array<{
    model_id: string;
    manifest_sha256: string;
    manifest_url: string;
    release_url: string;
    peak_vram_mib: number;
    peak_vram_bytes: number;
  }>;
}

export interface GoldenVectorsDoc {
  schema: string;
  tariffs_sha256: string;
  count: number;
  vectors: Array<{
    id: string;
    model_id: string;
    tariff_id: string;
    params: ScenarioParams;
    model_input: ModelInputMinimal;
    expected_batch: FinopsBatchSummary;
    expected_annual: AnnualProjection;
  }>;
}

export interface DashboardBundle {
  recordedLedger: FinopsLedgerDoc | null;
  sampleLedger: FinopsLedgerDoc;
  tariffsDoc: TariffsDoc;
  sourcesDoc: SourcesDoc;
  initialMode: ProvenanceMode;
  fallbackReason: string | null;
  upstreamReachable: boolean;
  browserVerified: boolean;
}
