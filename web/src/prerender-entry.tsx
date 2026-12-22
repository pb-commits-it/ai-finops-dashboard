export function renderSkeletonScreens(): Record<string, string> {
  const pages: Array<[string, string]> = [
    ['index.html', 'overview'],
    ['overview.html', 'overview'],
    ['tokens-latency.html', 'tokens-latency'],
    ['simulator.html', 'simulator'],
    ['method.html', 'method'],
  ];
  const out: Record<string, string> = {};
  for (const [file, page] of pages) {
    out[file] =
      `<main id="main"><h1>Project 9 · AI FinOps (${page})</h1><p>Demo · fictional client · Synthetic data</p></main>`;
  }
  return out;
}
