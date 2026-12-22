# Architecture Decision Records (`D1`–`D8`)

| ADR | Decision | Summary |
|---|---|---|
| [`001-static-browser-app-and-offline-cli.md`](001-static-browser-app-and-offline-cli.md) | `D1` | Pure static browser app + offline Python `ai-finops` CLI; zero host daemon, zero database, `/api/` returns `404` |
| [`002-standalone-clone-and-sample-fallback.md`](002-standalone-clone-and-sample-fallback.md) | `D2` | Standalone clean-clone build + SHA-verified Project 10 reader + deterministic 24-ticket `field.example-run.v1` fallback |
| [`003-three-tier-provenance-and-parametric-energy.md`](003-three-tier-provenance-and-parametric-energy.md) | `D3` | Strict three-tier provenance (`measured`, `published_tariff`, `scenario_parameter`) and honest parametric `TDP × model_seconds` energy (`payload.energy = []`) |
| [`004-eight-bucket-partition-and-controls.md`](004-eight-bucket-partition-and-controls.md) | `D4` | Mutually-exclusive 8-bucket operational partition (`N = 300` conserved) and mandatory negative accounting controls |
| [`005-pinned-cloud-tariff-schedule.md`](005-pinned-cloud-tariff-schedule.md) | `D5` | Versioned, dated (`2026-12-21`) public cloud-API list-price tariff schedule with counterfactual honesty rules |
| [`006-sse-token-and-duration-conservation.md`](006-sse-token-and-duration-conservation.md) | `D6` | Exact sub-step SSE prompt/completion token and monotonic nanosecond duration conservation across all 3,006 responses |
| [`007-offline-verification-and-webcrypto.md`](007-offline-verification-and-webcrypto.md) | `D7` | One-command offline verification (`ai-finops verify --strict`), Python↔TypeScript golden parity, and browser WebCrypto SHA-256 checks |
| [`008-prerendered-sheets-and-ephemeral-simulator.md`](008-prerendered-sheets-and-ephemeral-simulator.md) | `D8` | Prerendered Direction 1 sheets, `0` `innerHTML`, ephemeral RAM-only simulator sliders, and fallback honesty strip switching |
