# Case Study Draft · Pricing Resolved Tickets, Not Raw Tokens (`ai-finops-dashboard`)

> **Demo · fictional client · synthetic data.** Fictional client (**Cotter & Key**), 100% synthetic data (`support-replay-v1` and `finops-sample-v1`). Every figure below is recomputed offline from Project 10's content-addressed `field.recorded-run.v1` bundles recorded on **one 12 GB RTX 5070** via `ai-finops verify --strict`.

## 1. The problem

After replaying three open-weights support agents across **300 held-out synthetic tickets** in Project 10 (`shadow-replay-harness`), Cotter & Key's operations lead needed to answer a straightforward procurement question: *which model + approval-gate configuration actually lowers support-desk cost without leaking unauthorized credits?*

Evaluating models by `$/1M tokens` or raw engine throughput gave the wrong answer twice over:
- `Mistral-Nemo-Instruct-2407` emitted the fewest total tokens (`1,408,075`), yet left `148 / 300` tickets unresolved (`missed`) and spent `11.54 s` of active GPU time per resolved ticket.
- `Qwen3-8B` ran at the highest engine throughput (`3,866.8` total prompt + completion tokens / active model s across `1,826,034` engine tokens — `97.4%` prompt — and `472.229 s` vs `2,053.9` on `Qwen3-14B` and `1,196.7` on `Mistral-Nemo-Instruct-2407`; `101.8` completion tokens / active model s vs `57.9` on `Qwen3-14B` and `68.8` on `Mistral-Nemo-Instruct-2407` across combined prefill + decode time, never isolated decode speed), yet under **Policy v1 (ungated)** — Project 10's recorded policy that posts sub-`$500.00` credits and return authorizations without human approval — posted 24 unauthorized credits ($5,630.78 proposed) and 57 unauthorized returns (81 incidents × $65 remediation = $5,265), turning `$0.0203` of local GPU inference into a **`$5,917.52` batch desk bill**.

## 2. Constraints & provenance rules

- **Zero host daemon:** Built to be served as static files at `/support/ai-finops-dashboard/` (not deployed yet; local walkthrough serves static files only and returns HTTP `404` on `/api/*`); zero server memory, zero database, zero cookies or browser storage.
- **Standalone & offline reproducible:** Ships compiled SHA-256-bound projections (`projections/srh-run2.finops.v1.json`) and a deterministic 24-ticket `field.example-run.v1` fallback pack (`samples/finops-sample-v1/`, `recorded: false`) so a standalone clone builds, tests, and runs `./scripts/walkthrough.sh` with zero sibling repositories.
- **Three non-overlapping provenance tiers:** Every number is badged `measured` (from verified Project 10 bundles on **one 12 GB RTX 5070**), `published_tariff` (`tariffs/cloud-pricing.v1.json`, dated `2026-12-21`), or `scenario_parameter` (visitor-adjustable slider).
- **Honest energy accounting (`payload.energy = []`):** Because hardware NVML joule counters were not sampled during Project 10's replay (`payload.energy = []`), GPU watt-hours are computed parametrically (`model_seconds × TDP_watts / 3,600`) and explicitly disclosed as parametric rather than fabricated sensor readings.

## 3. What was built

1. **Sub-step SSE compiler & conservation verifier (`ai-finops compile | verify`):** Parses all `3,006` streamed SSE response bodies across `900` traces, separating step-1 prefill from step 2+ tool-loop context re-prefills (`71.5%–77.7%` of prompt tokens) and enforcing exact equality against `payload.tokens.engine.value` and `payload.timing.attempt.model_seconds.value`.
2. **Eight-bucket operational partition & negative controls (`ai-finops controls --check`):** Maps every ticket into one of eight mutually-exclusive buckets (`B1`..`B8`, `N = 300` conserved), and six offline negative controls prove that dropped retry tokens, consistent sub-step token drops against pinned source anchors, uncounted human-escalation minutes, silent cent truncation, fabricated measured energy, and tampered tariffs fail closed.
3. **Prerendered Preact viewer & parity-tested ROI simulator:** Four static screens (`overview.html`, `tokens-latency.html`, `simulator.html`, `method.html`) rendered strictly via Preact elements and text nodes (`0` `innerHTML`), with `web/src/accounting.ts` verified identical to `src/ai_finops/accounting.py` across `50` golden scenario vectors.

## 4. Results (`300` held-out tickets on one 12 GB RTX 5070)

Human-only 300-ticket baseline (`8.0 min` handle at `$36.00/h`): **`$1,440.00`** (`$4.80/ticket`). Project 10 recorded the three models under Policy v1 (ungated) only; **Project 7 write-gated desk (modelled)** is modelled with Project 7's write gate in front of Project 10's recorded proposals — no recorded run went through Project 7's live gate. For `Qwen3-14B`, the modelled desk is **`$676.23`** (`$2.25` per incoming ticket, 95% cluster-bootstrap interval **`$2.01–$2.51`**; **`$2.99`** per resolved ticket; **`-53.0%`** vs `$1,440.00`, 95% interval about **`48%–58%`** lower than `$4.80`), assuming the reviewer rejects every wrong proposal, a `1.5-minute` review (assumed scenario parameter, not measured by Project 7), and an `8.0-minute` full human handle at `$36/h` (visitor-adjustable inputs).

| Model | Bundle `manifest.json` SHA-256 | Engine tokens (`tok / res`) | Active GPU `s` (`s / res`) | Parametric `Wh` (`C_inf`) | Policy v1 (ungated) | Project 7 write-gated desk (modelled) (`$/res` · vs human) |
|---|---|---:|---:|---:|---:|---:|
| `Qwen3-8B` | `236da7c002d0cd3f03c1938a92e70f956d369e8fd185727b11806da40d405cbb` | `1,826,034` (`15,217`) | `472.229 s` (`3.94 s`) | `32.79 Wh` (`$0.0203`) | `$5,917.52` (`$49.31`) | `$1,073.72` (`$8.95` · `-25.4%`) |
| `Mistral-Nemo-Instruct-2407` | `4762b6ed6dc9d7e88365cb8648f6521f9bd7763660e518adccb60b1a996e3d5d` | `1,408,075` (`13,805`) | `1,176.588 s` (`11.54 s`) | `81.71 Wh` (`$0.0507`) | `$2,890.85` (`$28.34`) | `$1,126.25` (`$11.04` · `-21.8%`) |
| **`Qwen3-14B`** | `27f381008b36600216b47896da23775a8f3b2afd8ec53cc978714afe62fa494b` | **`1,613,124` (`7,138`)** | **`785.400 s` (`3.48 s`)** | **`54.54 Wh` (`$0.0338`)** | **`$2,769.63` (`$12.26`)** | **`$676.23` (`$2.99` · `-53.0%`)** |

### Scenario

- **Scenario at 100 synthetic tickets/day: $175,200/yr human-only vs $82,275/yr modelled** (`36,500` synthetic tickets/yr extrapolated from the `300` held-out tickets under visitor-adjustable wage, review, and handle-time inputs), requiring **`4.36 min/day` (`0.30%` of 24 h)** of active GPU time on **one 12 GB RTX 5070** (`$4.11/yr` parametric local electricity + amortization vs `$24.22/yr` hosted `qwen/qwen3-14b` list-price token equivalent).

## 5. Check every number yourself

```sh
./scripts/setup.sh fullstack
./scripts/verify.sh
uv run --locked ai-finops verify --strict
uv run --locked ai-finops controls --check
./scripts/walkthrough.sh --check
```
