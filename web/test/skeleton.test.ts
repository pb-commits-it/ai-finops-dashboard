import { describe, expect, it } from 'vitest';
import { renderSkeletonScreens } from '../src/prerender-entry.tsx';

describe('slice 1 viewer skeleton', () => {
  it('renders all five entry html slots with demo labels', () => {
    const screens = renderSkeletonScreens();
    expect(Object.keys(screens)).toEqual([
      'index.html',
      'overview.html',
      'tokens-latency.html',
      'simulator.html',
      'method.html',
    ]);
    for (const html of Object.values(screens)) {
      expect(html).toContain('Demo · fictional client · Synthetic data');
    }
  });
});
