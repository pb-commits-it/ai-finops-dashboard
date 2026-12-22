import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { describe, expect, it } from 'vitest';
import {
  computeAnnualProjection,
  computeFinopsSummary,
} from '../src/accounting.ts';
import type { GoldenVectorsDoc, TariffsDoc } from '../src/types.ts';

const rootDir = fileURLToPath(new URL('../..', import.meta.url));

describe('accounting.ts <-> accounting.py golden vector parity', () => {
  it('matches all 50 Python golden vectors across batch and annual projections', () => {
    const gv = JSON.parse(
      readFileSync(resolve(rootDir, 'projections/golden-vectors.v1.json'), 'utf8'),
    ) as GoldenVectorsDoc;
    const tariffsDoc = JSON.parse(
      readFileSync(resolve(rootDir, 'tariffs/cloud-pricing.v1.json'), 'utf8'),
    ) as TariffsDoc;
    const tariffsById = Object.fromEntries(
      tariffsDoc.tariffs.map((t) => [t.id, t]),
    );

    expect(gv.vectors.length).toBe(50);
    for (const vec of gv.vectors) {
      const tf = tariffsById[vec.tariff_id];
      expect(tf).toBeDefined();
      const gotBatch = computeFinopsSummary(
        vec.model_input,
        vec.params,
        vec.params.gate_under_500,
      );
      const gotAnnual = computeAnnualProjection(vec.model_input, vec.params, tf);
      expect(gotBatch).toEqual(vec.expected_batch);
      expect(gotAnnual).toEqual(vec.expected_annual);
    }
  });
});
