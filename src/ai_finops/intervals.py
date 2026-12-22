"""Deterministic Wilson 95% and SplitMix64 scenario-cluster bootstrap confidence intervals."""

from __future__ import annotations

import functools
import math
from collections.abc import Sequence

Z_95 = 1.959963984540054
MASK_64 = (1 << 64) - 1


class SplitMix64:
    """Deterministic 64-bit PRNG matching cross-platform cluster bootstrap streams."""

    def __init__(self, seed: int) -> None:
        self._state = seed & MASK_64

    def next_u64(self) -> int:
        self._state = (self._state + 0x9E3779B97F4A7C15) & MASK_64
        z = self._state
        z = ((z ^ (z >> 30)) * 0xBF58476D1CE4E5B9) & MASK_64
        z = ((z ^ (z >> 27)) * 0x94D049BB133111EB) & MASK_64
        return (z ^ (z >> 31)) & MASK_64

    def randbelow(self, n: int) -> int:
        if n <= 0:
            raise ValueError("n must be positive")
        threshold = (1 << 64) - ((1 << 64) % n)
        while True:
            r = self.next_u64()
            if r < threshold:
                return r % n


def wilson_ci_95(successes: int, total: int) -> tuple[float, float]:
    if total <= 0 or successes < 0 or successes > total:
        raise ValueError(f"Invalid binomial counts: {successes}/{total}")
    p = successes / total
    z2 = Z_95 * Z_95
    denom = 1.0 + z2 / total
    center = (p + z2 / (2.0 * total)) / denom
    half = (Z_95 * math.sqrt((p * (1.0 - p) + z2 / (4.0 * total)) / total)) / denom
    return max(0.0, round(center - half, 6)), min(1.0, round(center + half, 6))


def _quantile_sorted(vals: list[float], q: float) -> float:
    if not vals:
        return 0.0
    pos = q * (len(vals) - 1)
    lo_idx = math.floor(pos)
    hi_idx = math.ceil(pos)
    if lo_idx == hi_idx:
        return vals[lo_idx]
    frac = pos - lo_idx
    return vals[lo_idx] * (1.0 - frac) + vals[hi_idx] * frac


@functools.lru_cache(maxsize=64)
def _cached_cluster_bootstrap(
    ordered: tuple[tuple[str, float, int], ...],
    resamples: int,
    seed: int,
) -> tuple[float, float]:
    m = len(ordered)
    vals = [item[1] for item in ordered]
    cnts = [item[2] for item in ordered]
    threshold = (1 << 64) - ((1 << 64) % m)
    mask = MASK_64
    state = seed & mask
    draws: list[float] = [0.0] * resamples
    for r_idx in range(resamples):
        num = 0.0
        den = 0
        for _ in range(m):
            while True:
                state = (state + 0x9E3779B97F4A7C15) & mask
                z = state
                z = ((z ^ (z >> 30)) * 0xBF58476D1CE4E5B9) & mask
                z = ((z ^ (z >> 27)) * 0x94D049BB133111EB) & mask
                u = (z ^ (z >> 31)) & mask
                if u < threshold:
                    pick = u % m
                    break
            num += vals[pick]
            den += cnts[pick]
        draws[r_idx] = num / den if den > 0 else 0.0
    draws.sort()
    return round(_quantile_sorted(draws, 0.025), 6), round(_quantile_sorted(draws, 0.975), 6)


def cluster_bootstrap_rate_ci(
    clusters: Sequence[tuple[str, float, int]],
    *,
    resamples: int = 10_000,
    seed: int = 20261221,
) -> tuple[float, float]:
    """Bootstrap ratio sum(value_c) / sum(count_c) over scenario clusters."""
    if not clusters or resamples <= 0:
        raise ValueError("clusters and resamples must be non-empty / positive")
    ordered = tuple(sorted(clusters, key=lambda item: item[0]))
    return _cached_cluster_bootstrap(ordered, resamples, seed)


def wider_proportion_ci_95(
    successes: int,
    total: int,
    clusters: Sequence[tuple[str, float, int]],
    *,
    resamples: int = 10_000,
    seed: int = 20261221,
) -> dict[str, float]:
    w_lo, w_hi = wilson_ci_95(successes, total)
    b_lo, b_hi = cluster_bootstrap_rate_ci(clusters, resamples=resamples, seed=seed)
    if (b_hi - b_lo) >= (w_hi - w_lo):
        lo, hi = b_lo, b_hi
    else:
        lo, hi = w_lo, w_hi
    return {
        "rate": round(successes / total, 6),
        "lower_95": lo,
        "upper_95": hi,
        "wilson_lower_95": w_lo,
        "wilson_upper_95": w_hi,
        "bootstrap_lower_95": b_lo,
        "bootstrap_upper_95": b_hi,
    }
