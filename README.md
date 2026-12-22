# `ai-finops-dashboard`

> **Demo · fictional client · synthetic data.** Cotter & Key is a fictional industrial parts distributor. Every support ticket, order, account, and dollar figure in this repository is synthetic.

Raw model-card or cloud-API token prices (`$/1M tokens`) mislead support-desk buyers when multi-step tool loops, human escalations, and unauthorized sub-`$500.00` credits are priced in. `ai-finops-dashboard` compiles and verifies unit-economics ledgers across **300 held-out synthetic support tickets** (`3,006` streamed SSE responses) replayed in Project 10 (`shadow-replay-harness`) across **three open-weights models** on **one 12 GB RTX 5070**, and serves a prerendered static dashboard with an ephemeral client-side ROI simulator.

![Architecture diagram](docs/architecture.svg)

## Held-out FinOps results (`n = 300`, `Q4_K_M` GGUF on one 12 GB RTX 5070)

Every figure below is recomputed offline from `projections/srh-run2.finops.v1.json` by `ai-finops verify --strict` under baseline desk defaults (`$36.00/hr` specialist wage, `8.0 min` full handle = `$4.80`, `1.5 min` approval review = `$0.90`, `$65.00/incident` unattended wrong-action remediation, `250 W` TDP, `$0.14/kWh`, `$0.12/active GPU-hr`; human-only 300-ticket desk = **`$1,440.00`**):

| Model (on `one 12 GB RTX 5070`) | Resolved (`/300`) | Engine tokens (`tok / resolved`) | Active GPU `s` (`s / resolved`) | Parametric GPU energy (`Wh` · local `C_inf`) | Policy v1 (`< $500` ungated) desk (`$/res`) | Project 7 write-gated desk (`$/res` · vs `$1,440` human) | Bundle `manifest.json` SHA-256 |
|---|---:|---:|---:|---:|---:|---:|---|
| `Qwen3-8B` | `120` (`40.0%`) | `1,826,034` (`15,217`) | `472.229 s` (`3.94 s`) | `32.79 Wh` · `$0.0203` | `$5,917.52` (`$49.31`) | `$1,073.72` (`$8.95` · `-25.4%`) | `236da7c002d0cd3f03c1938a92e70f956d369e8fd185727b11806da40d405cbb` |
| `Mistral-Nemo-Instruct-2407` | `102` (`34.0%`) | `1,408,075` (`13,805`) | `1,176.588 s` (`11.54 s`) | `81.71 Wh` · `$0.0507` | `$2,890.85` (`$28.34`) | `$1,126.25` (`$11.04` · `-21.8%`) | `4762b6ed6dc9d7e88365cb8648f6521f9bd7763660e518adccb60b1a996e3d5d` |
| **`Qwen3-14B`** | **`226` (`75.3%`)** | **`1,613,124` (`7,138`)** | **`785.401 s` (`3.48 s`)** | **`54.54 Wh` · `$0.0338`** | **`$2,769.63` (`$12.26`)** | **`$676.23` (`$2.99` · `-53.0%`)** | `27f381008b36600216b47896da23775a8f3b2afd8ec53cc978714afe62fa494b` |

### Key unit-economics findings

1. **Fewest raw tokens != lowest cost per resolved ticket:** Over `71%` of prompt tokens (`77.7%` on `Qwen3-8B`, `71.5%` on `Mistral-Nemo-Instruct-2407`, `74.7%` on `Qwen3-14B`) are step 2+ tool-loop context re-prefills across the `3,006` recorded SSE steps. `Mistral-Nemo-Instruct-2407` emitted the fewest total tokens (`1,408,075`) yet missed `148` tickets; `Qwen3-14B` (`1,613,124` tokens, `226/300` resolved) spent **`7,138` tokens and `3.48 s` per resolved ticket** — less than half the tokens per resolution of `Qwen3-8B` (`15,217`).
2. **Inference is `< 1%` of net desk cost; write gating flips ROI positive:** Local GPU electricity + amortization for all `300` tickets is `$0.0203`–`$0.0507`, whereas ungated sub-`$500.00` wrong actions (`81` on `Qwen3-8B`, `30` on `Mistral-Nemo`, `36` on `Qwen3-14B`) add `$1,950.00`–`$5,265.00` in remediation. Routing sub-`$500.00` write proposals through Project 7's `1.5 min` approval gate brings `Qwen3-14B` down from `$2,769.63` to **`$676.23`** (`$2.25` per incoming ticket, **`$2.99` per resolved ticket**, **`-53.0%`** vs the `$1,440.00` human-only desk).
3. **Honest parametric energy (`payload.energy = []`):** Hardware NVML joule counters were not sampled in Project 10's recorded bundles (`payload.energy = []`). Every energy figure is computed parametrically from recorded `client-monotonic` active GPU seconds × TDP watts (`250 W` baseline) and badged as `scenario_parameter` — never presented as measured hardware joules.
4. **Dated cloud-API list-price token equivalents (`2026-12-21`):** Pricing `Qwen3-14B`'s exact `1,567,619` prompt + `45,505` completion tokens against `tariffs/cloud-pricing.v1.json` yields `$0.1990` on hosted `qwen/qwen3-14b` (`5.9×` local GPU `$0.0338`) up to `$3.4083` on frontier `qwen/qwen3.8-max-0902` (`100.8×` local GPU), explicitly labelled as counterfactual list-price token equivalents.

## Live vs projections vs standalone sample fallback

| Surface | What runs or ships |
|---|---|
| **Live server / API** | **None.** Pure static assets at `/support/ai-finops-dashboard/`; `/support/ai-finops-dashboard/api/*` returns HTTP `404`. Zero daemon RSS, zero SQLite DB, zero cookies or browser storage. |
| **Compiled projections** | `projections/srh-run2.finops.v1.json` + SHA-256 receipt (`srh-run2.receipt.v1.json`), verified offline by `ai-finops verify --strict` and in the browser via WebCrypto `crypto.subtle.digest("SHA-256", ...)`. |
| **Standalone sample pack** | `samples/finops-sample-v1/` (`3` content-addressed `field.example-run.v1` bundles across `24` synthetic tickets, `recorded: false`), allowing a clean `git clone` with **zero** sibling repositories to build, test, run `field-kit recorded verify`, and render fallback mode cleanly. |

## Architecture decisions (`D1`–`D8`)

Full specification in [`docs/architecture.md`](docs/architecture.md) and ADRs in [`docs/adr/`](docs/adr/README.md):

- **D1 ([`001`](docs/adr/001-static-browser-app-and-offline-cli.md)):** Pure static TypeScript/Preact/Vite app + offline Python `ai-finops` CLI; zero host daemon.
- **D2 ([`002`](docs/adr/002-standalone-clone-and-sample-fallback.md)):** Standalone clean-clone build, SHA-verified `#10` reader, and 24-ticket `field.example-run.v1` fallback.
- **D3 ([`003`](docs/adr/003-three-tier-provenance-and-parametric-energy.md)):** Three-tier provenance (`measured`, `published_tariff`, `scenario_parameter`) and honest parametric energy (`payload.energy = []`).
- **D4 ([`004`](docs/adr/004-eight-bucket-partition-and-controls.md)):** Mutually-exclusive 8-bucket operational partition (`N = 300` conserved) and negative accounting controls.
- **D5 ([`005`](docs/adr/005-pinned-cloud-tariff-schedule.md)):** Versioned `2026-12-21` cloud-API list-price tariff schedule (`tariffs/cloud-pricing.v1.json`).
- **D6 ([`006`](docs/adr/006-sse-token-and-duration-conservation.md)):** Exact sub-step SSE token and monotonic nanosecond duration conservation across all `3,006` responses.
- **D7 ([`007`](docs/adr/007-offline-verification-and-webcrypto.md)):** One-command offline `ai-finops verify --strict`, 50-scenario Python↔TS golden parity, and browser WebCrypto SHA-256 checks.
- **D8 ([`008`](docs/adr/008-prerendered-sheets-and-ephemeral-simulator.md)):** Prerendered Direction 1 pages, `0` `innerHTML`, ephemeral RAM-only simulator sliders, and fallback honesty strip switching.

## Quick checks & local walkthrough (standalone, zero sibling repos needed)

```sh
./scripts/setup.sh fullstack
./scripts/verify.sh

# Individual offline checks run by scripts/verify.sh:
uv run --locked ai-finops controls --check
uv run --locked ai-finops sample --check
uv run --locked ai-finops verify --strict
npm run check
./scripts/walkthrough.sh --check

# Start interactive loopback walkthrough on http://127.0.0.1:8709/overview.html (Ctrl-C cleans up):
./scripts/walkthrough.sh
```

To recompile `projections/srh-run2.finops.v1.json` from a local checkout of `pb-commits-it/shadow-replay-harness`:

```sh
uv run --locked ai-finops compile --srh-root ../shadow-replay-harness
uv run --locked ai-finops verify --strict --upstream-srh-root ../shadow-replay-harness
```

## Documentation & licence

- Architecture overview & diagram: [`docs/architecture.md`](docs/architecture.md), [`docs/architecture.svg`](docs/architecture.svg)
- Architecture Decision Records: [`docs/adr/`](docs/adr/README.md)
- Case study draft: [`docs/case-study-draft.md`](docs/case-study-draft.md)
- Licence: MIT (`LICENSE`); subset OFL-1.1 fonts in `web/vendor/field-kit-design/fonts/` carry their licences alongside them and are bound in `.field/binaries.json`.
