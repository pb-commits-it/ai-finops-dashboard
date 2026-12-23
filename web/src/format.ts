/**
 * Exact IEEE-754 binary64 round-half-to-even matching Python's built-in round(float, ndigits).
 */
export function roundHalfEven(value: number, decimals: number): number {
  if (!Number.isFinite(value)) {
    throw new Error(`Non-finite number in roundHalfEven: ${String(value)}`);
  }
  if (value === 0) return 0;

  const buf = new ArrayBuffer(8);
  const view = new DataView(buf);
  view.setFloat64(0, Math.abs(value), false);
  const bits = view.getBigUint64(0, false);
  const rawExp = Number((bits >> 52n) & 0x7ffn);
  const frac = bits & ((1n << 52n) - 1n);

  const sig = rawExp === 0 ? frac : (1n << 52n) | frac;
  const exp2 = (rawExp === 0 ? 1 : rawExp) - 1023 - 52;
  const pow10 = 10n ** BigInt(decimals);

  let num = sig * pow10;
  let den = 1n;
  if (exp2 >= 0) {
    num <<= BigInt(exp2);
  } else {
    den <<= BigInt(-exp2);
  }

  let q = num / den;
  const rem2 = (num % den) * 2n;
  if (rem2 > den || (rem2 === den && (q & 1n) === 1n)) {
    q += 1n;
  }

  const out = Number(`${q.toString()}e-${decimals}`);
  return value < 0 ? (out === 0 ? 0 : -out) : out;
}

export function fmtInt(v: number): string {
  return Math.round(v).toLocaleString('en-US');
}

export function fmtUsd0(v: number): string {
  const rounded = Math.round(v);
  const sign = rounded < 0 ? '-' : '';
  return `${sign}$${Math.abs(rounded).toLocaleString('en-US', {
    minimumFractionDigits: 0,
    maximumFractionDigits: 0,
  })}`;
}

export function fmtUsd2(v: number): string {
  const sign = v < 0 ? '-' : '';
  return `${sign}$${Math.abs(v).toLocaleString('en-US', {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  })}`;
}

export function fmtUsd4(v: number): string {
  return `$${v.toFixed(4)}`;
}

export function fmtUsd6(v: number): string {
  return `$${v.toFixed(6)}`;
}

export function fmtSignedPct1(v: number): string {
  const sign = v >= 0 ? '+' : '';
  return `${sign}${v.toFixed(1)}%`;
}
