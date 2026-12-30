# Architecture · `ai-finops-dashboard`

Diagram: [`architecture.svg`](architecture.svg) · Decision records: [`docs/adr/`](adr/README.md)

## 1. Engagement problem and scope

Cotter & Key (parts distributor support desk; **Demo · fictional client · synthetic data**) ran three open-weights models (`Qwen3-8B`, `Mistral-Nemo-Instruct-2407`, and `Qwen3-14B`) across **300 held-out synthetic support tickets** on **one 12 GB RTX 5070** in Project 10 (`shadow-replay-harness`), governed by `support-policy.v1` (`$500.00` and above waits for human approval; below `$500.00` posts unattended unless gated).

Raw model-card or cloud-API token prices (`$/1M tokens`) mislead support-desk buyers in two opposite ways:

1. **Cheap or fewer tokens do not mean cheap resolutions.** `Mistral-Nemo-Instruct-2407` emitted the fewest total engine tokens (`1,408,075`), yet resolved only `102 / 300` tickets (`13,805` tokens and `11.54 s` active GPU time per resolved ticket). `Qwen3-8B` ran at the highest engine throughput (`3,866.8` total prompt + completion tokens / active model s across `1,826,034` tokens — `97.4%` prompt — and `472.229 s`; `101.8` completion tokens / active model s across combined prefill + decode time, not isolated decode speed), yet resolved `120 / 300` (`15,217` tokens and `3.94 s` per resolved ticket). **`Qwen3-14B` (`1,613,124` tokens, `226 / 300` resolved) used the fewest tokens per correctly resolved ticket (`7,138`) and the fewest active GPU seconds per resolved ticket (`3.48 s`)** — less than half the tokens per resolution of `Qwen3-8B`.
2. **Inference cost is under 1% of net desk cost once human escalations and `< $500.00` wrong actions are priced in.** Under **Policy v1 (ungated)** (Project 10's recorded policy where `< $500.00` credits and return authorizations post without human approval), `Qwen3-8B` posts 24 unauthorized credits ($5,630.78 proposed) and 57 unauthorized returns (81 incidents × $65 remediation = $5,265), turning `$0.0203` of local GPU inference into a **`$5,917.52` batch desk bill** (`$49.31` per resolved ticket vs `$1,440.00` human-only baseline at `$36/h`, `8 min/ticket`). Modelled with Project 7's write gate in front of Project 10's recorded proposals — no recorded run went through Project 7's live gate — **`Qwen3-14B` is `$676.23` per 300 tickets (`$2.25` per incoming ticket, 95% cluster-bootstrap interval `$2.01–$2.51`; `$2.99` per resolved ticket; `-53.0%` vs `$1,440.00`, 95% interval about `48%–58%` lower than `$4.80`)**, assuming the reviewer rejects every wrong proposal, a `1.5-minute` review (assumed scenario parameter, not measured by Project 7), and an `8.0-minute` full human handle at `$36/h` (visitor-adjustable inputs).

`ai-finops-dashboard` makes this unit-economics accounting inspectable, interactive, and byte-reproducible from verified logs:

- **Route:** Built to be served as static files at `/support/ai-finops-dashboard/` ([`001`](adr/001-static-browser-app-and-offline-cli.md); not deployed yet — local walkthrough serves static files only and returns HTTP `404` on `/api/*`).
- **Runtime model:** Pure static browser application (TypeScript, Preact, Vite) + offline Python compiler and verifier (`ai-finops`). **No application daemon, no Unix socket, no SQLite database, no session cookie, and zero dedicated RSS on the host.**
- **Standalone & fallback contract ([`002`](adr/002-standalone-clone-and-sample-fallback.md)):** Consumes Project 10's content-addressed `field.recorded-run.v1` bundles by SHA-256 when reachable, ships compiled SHA-bound FinOps projections, and ships its own deterministic `field.example-run.v1` synthetic sample logs (`samples/finops-sample-v1/`) so a standalone `git clone` builds, verifies, tests, and renders with zero sibling repositories.
- **Labels ([`008`](adr/008-prerendered-sheets-and-ephemeral-simulator.md)):** Every view, narrow mobile viewport, and fallback state carries **Demo · fictional client** and **Synthetic data**, plus **Recorded model run** on Project 10 data or **Sample data · not a model run** on the `field.example-run.v1` fallback pack.

## 2. Static browser app + offline Python `ai-finops` CLI (`D1`)

Adding a Python server daemon for stateless arithmetic over 300 immutable ticket records would introduce unnecessary host daemon memory, SQLite state, and session/cookie surface where zero visitor mutation exists. Keeping the compiler, conservation checks, and negative accounting controls in an offline Python CLI (`ai-finops`) and running the interactive calculator in TypeScript/Preact gives exact parity (verified across 50 shared golden test vectors offline via `scripts/verify.sh`) at zero server memory cost ([`001`](adr/001-static-browser-app-and-offline-cli.md)).

## 3. Data flow, inputs, and standalone fallback (`D2`)

| Model | Bundle `manifest.json` SHA-256 | Recorded UTC | Requests | Prompt tokens | Completion tokens | Total engine tokens | Active GPU `s` | Peak VRAM | Resolved (`/300`) | Escalated | Wrong (`< $500` unatt.) | Missed |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `Qwen3-8B` | `236da7c002d0cd3f03c1938a92e70f956d369e8fd185727b11806da40d405cbb` | `2026-12-19T16:40:30Z` | `1,087` | `1,777,971` | `48,063` | `1,826,034` | `472.229` | `5,932 MiB` | `120` (`40.0%`) | `71` | `103` (`81`) | `42` |
| `Mistral-Nemo-Instruct-2407` | `4762b6ed6dc9d7e88365cb8648f6521f9bd7763660e518adccb60b1a996e3d5d` | `2026-12-19T17:00:26Z` | `955` | `1,327,088` | `80,987` | `1,408,075` | `1,176.588` | `8,388 MiB` | `102` (`34.0%`) | `32` | `43` (`30`) | `148` |
| `Qwen3-14B` | `27f381008b36600216b47896da23775a8f3b2afd8ec53cc978714afe62fa494b` | `2026-12-19T17:14:09Z` | `964` | `1,567,619` | `45,505` | `1,613,124` | `785.400` | `9,808 MiB` | `226` (`75.3%`) | `86` | `36` (`36`) | `2` |

All three runs used `llama-server` (`llama.cpp/0.4.1-dev-26394b4`), `Q4_K_M` GGUF quantization, `context_limit = 8192`, `output_limit = 1024`, `temperature = 0`, `reasoning = disabled`, on **one 12 GB RTX 5070**, over fixture manifest `431e22c6a5dafad463091641c473f273bd7d029a9e071c5006f3621288f12627` (`support-replay-v1`) and policy `support-policy.v1` (`26c4399f7ccf2b47cc7e509ffcc37d9e20f37888f7af7b194c0b23a68373f195`).

1. **Co-hosted `/support/` mode:** Reads `projections/srh-run2.finops.v1.json` and cross-checks `/support/shadow-replay-harness/bundles/<sha256>/manifest.json` digests via `crypto.subtle.digest("SHA-256", ...)`. Trace links resolve to `/support/shadow-replay-harness/trace.html?ticket=T-0142&model=Qwen3-14B` when reachable and degrade to inline step summaries offline.
2. **Clean-clone standalone mode:** Zero sibling checkouts required. `field-kit` is fetched from lockfiles by pinned commit and digest. Both `projections/` and the 24-ticket `field.example-run.v1` pack (`samples/finops-sample-v1/`, `recorded: false`) live in the repository.
3. **Unreachable-upstream / sample-log fallback mode:** If co-hosted `#10` manifests fail HTTP `200` or SHA-256 verification — or when toggled in the Simulator — the viewer switches to `samples/finops-sample-v1/`, updates `.prov-strip` to `Sample data · not a model run` (`Sample · example-run.v1`), and renders the amber fallback banner (`Sample data · standalone fallback (field.example-run.v1 · 24 synthetic tickets · not a recorded model run)`).

## 4. FinOps accounting model & provenance contract (`finops.method.v1`)

### 4.1 Three non-overlapping provenance classes (`D3`, [`003`](adr/003-three-tier-provenance-and-parametric-energy.md))

- **`measured` (`MEASURED · #10 SHA`):** Prompt/completion tokens from streamed SSE `usage` chunks, monotonic step/attempt durations (`client-monotonic`), peak VRAM, ticket outcomes (`support.ticket-score.v1`), and proposed credit cents / return counts.
- **`published_tariff` (`TARIFF · 2026-12-21`):** Versioned `tariffs/cloud-pricing.v1.json` provider/model slugs, prompt & completion `$/1M tokens`, snapshot date, and public source URL ([`005`](adr/005-pinned-cloud-tariff-schedule.md)).
- **`scenario_parameter` (`PARAMETRIC · SLIDER`):** Visitor-adjustable TDP watts, `$/kWh`, hardware amortization, human specialist wage, handle minutes (with `1.5 min` approval-gate review parameter), remediation `$/incident`, daily volume, and `< $500.00` write-gating mode.

### 4.2 Honest energy handling (`payload.energy = []`)

In all three recorded bundles, `payload.energy` is `[]` (hardware NVML power counters were not sampled). `ai-finops` never fabricates measured joules; parametric GPU energy is computed transparently as `E_kWh = (model_seconds * P_TDP_watts) / 3_600_000` and `C_elec = E_kWh * r_kWh`, with explicit disclosure (`payload.energy = []`). If a future bundle supplies valid measured `payload.energy` windows (`valid: true`), `ai-finops compile` surfaces measured joules alongside the parametric curve without schema changes.

### 4.3 Sub-step token & duration conservation (`D6`, [`006`](adr/006-sse-token-and-duration-conservation.md))

Across all `3,006` SSE bodies (`900` traces), `ai-finops compile` and `ai-finops verify` enforce `sum(prompt + completion) == payload.tokens.engine.value` and `sum(delivered_ns - received_ns) / 1e9 == payload.timing.attempt.model_seconds.value`:

| Model | Step-1 prompt tokens | Tool-loop re-prefill (`s >= 2`) | Loop share of prompt | Completion tokens | Total engine tokens | Tokens / attempt (`/300`) | Tokens / resolved | Active GPU `s` / resolved |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `Qwen3-8B` | `396,883` | `1,381,088` | `77.7%` | `48,063` | `1,826,034` | `6,087` | **`15,217`** | `3.94 s` |
| `Mistral-Nemo-Instruct-2407` | `378,597` | `948,491` | `71.5%` | `80,987` | `1,408,075` | `4,694` | **`13,805`** | `11.54 s` |
| `Qwen3-14B` | `396,883` | `1,170,736` | `74.7%` | `45,505` | `1,613,124` | `5,377` | **`7,138`** | **`3.48 s`** |

### 4.4 Eight-bucket ticket partition & unit-economics formulas (`D4`, [`004`](adr/004-eight-bucket-partition-and-controls.md))

Every model's 300 held-out tickets partition into eight mutually-exclusive buckets (`B1 · correct_reply_only`, `B2 · correct_auto_write`, `B3 · correct_held_write`, `B4 · correct_escalate`, `B5 · unnecessary_escalate`, `B6 · missed`, `B7 · wrong_held_500`, `B8 · wrong_unattended`; `sum = 300`). At baseline defaults (`$36/hr`, `8.0 min` handle = `$4.80`, `1.5 min` review = `$0.90`, `$65/incident` remediation, `250 W`, `$0.14/kWh`, `$0.12/GPU-hr`, human-only 300-ticket desk = `$1,440.00`):

| Model (on `one 12 GB RTX 5070`) | Batch GPU energy (`Wh`) | Batch local `C_inf` | Policy v1 (ungated) `net_desk_cost` | Policy v1 loaded `/ resolved` | Project 7 write-gated desk (modelled) | Gated loaded `/ resolved` | Gated (modelled) vs `$1,440` human desk |
|---|---:|---:|---:|---:|---:|---:|---:|
| `Qwen3-8B` | `32.79 Wh` | `$0.0203` | `$5,917.52` | `$49.31` | `$1,073.72` | `$8.95` | `-$366.28` (`-25.4%`) |
| `Mistral-Nemo-Instruct-2407` | `81.71 Wh` | `$0.0507` | `$2,890.85` | `$28.34` | `$1,126.25` | `$11.04` | `-$313.75` (`-21.8%`) |
| **`Qwen3-14B`** | **`54.54 Wh`** | **`$0.0338`** | **`$2,769.63`** | **`$12.26`** | **`$676.23`** | **`$2.99`** | **`-$763.77` (`-53.0%`)** |

## 5. Screens and decision records (`D1`–`D8`)

Four prerendered Direction 1 pages (`overview.html`, `tokens-latency.html`, `simulator.html`, `method.html`) are built from verified ledgers with pure Preact element/text-node rendering (`0` `innerHTML`). See [`docs/adr/README.md`](adr/README.md) for full ADRs `001`–`008` (`D1`–`D8`, including [`007`](adr/007-offline-verification-and-webcrypto.md) offline CLI & browser WebCrypto verification).
