# ADR 008 (`D8`) — Prerendered Direction 1 sheets, zero `innerHTML`, and ephemeral simulator honesty contract

## Context

Static dashboards should render complete baseline metrics even with JavaScript disabled, prevent DOM injection by avoiding HTML string sinks, keep visitor scenario adjustments strictly ephemeral, and never show a `"Recorded model run"` badge when displaying standalone synthetic fallback data.

## Decision

1. Prerender all four screens (`overview.html`, `tokens-latency.html`, `simulator.html`, `method.html`, plus `index.html`) at build time from verified FinOps projections and hydrate interactive controls in Preact.
2. Enforce `0` `innerHTML`, `0` `outerHTML`, `0` `insertAdjacentHTML`, and `0` `dangerouslySetInnerHTML` across 100% of `web/src/**/*.{ts,tsx}` via ESLint, rendering all SVGs and text strictly as Preact elements and text nodes.
3. Hold simulator slider state in browser memory only (`0` network POSTs, `0` cookies, `0` `localStorage`/`sessionStorage`). When sample fallback mode is active, switch `.prov-strip` to `Sample data · not a model run` (`Sample · example-run.v1`) and update the best-model KPI card label to the active synthetic sample model.

## Consequences

- Full no-JS baseline readability, structural XSS immunity, zero persistent visitor tracking, and unmistakable provenance labelling in every mode.
