#!/usr/bin/env python3
"""Measure how correlated the output words are, as stochastic-computing sources.

In stochastic computing (SC), a value x in [0, 1) becomes a bitstream by
comparing a random word with x on every clock. Two streams that should be
independent (for example the two inputs of an AND gate, which multiplies them)
must come from uncorrelated random words, or the result is biased.

The words of parallel_lfsr are consecutive LFSR states, so word k+1 is word k
shifted left by one bit: the streams are strongly correlated. The ROT parameter
rotates word k left by k*ROT bits, which costs no gates. This script measures
the stochastic-computing correlation (SCC, Alaghi and Hayes 2013) for every ROT
and writes docs/img/correlation.png and a Markdown table.

    python scripts/plot_sequence.py [--width 8] [--taps 0x8E]
"""
from __future__ import annotations

import argparse
import itertools
import pathlib

import numpy as np

from lfsr_model import ParallelLFSR, period, step, taps_mask

ROOT = pathlib.Path(__file__).resolve().parents[1]
BLUE, ORANGE, AQUA = "#257de0", "#f47230", "#00b894"
INK, INK2, GRID, REF = "#191919", "#666666", "#e6e6e6", "#9ca3af"


def words_over_period(width, words, taps, rot, seed=1):
    """(period, words) array of output words over one full LFSR period."""
    n = (1 << width) - 1
    m = ParallelLFSR(width, words, taps, seed, rot)
    out = np.empty((n, words), dtype=np.int64)
    for t in range(n):
        out[t] = m.words_out
        m.clock(1, 0, seed)
    return out


def scc_matrix(a, b, levels):
    """|SCC| for every pair (x, y) of levels, streams a < x and b < y."""
    A = (a[None, :] < levels[:, None]).astype(float)
    B = (b[None, :] < levels[:, None]).astype(float)
    n = a.size
    px, py = A.mean(1)[:, None], B.mean(1)[None, :]
    pxy = A @ B.T / n
    d = pxy - px * py
    pos = np.minimum(px, py) - px * py
    neg = px * py - np.maximum(px + py - 1, 0)
    den = np.where(d > 0, pos, neg)
    return np.abs(np.divide(d, den, out=np.zeros_like(d), where=den > 1e-12))


def and_error(a, b, levels, width):
    """Mean |error| of SC multiplication (AND of a < x and b < y), in percent."""
    A = (a[None, :] < levels[:, None]).astype(float)
    B = (b[None, :] < levels[:, None]).astype(float)
    prod = A @ B.T / a.size
    exact = np.outer(levels, levels) / float(1 << width) ** 2
    return float(np.abs(prod - exact).mean() * 100)


def independent_pair(width, taps, n):
    """Two LFSRs with different seeds and different taps, for reference."""
    alt = next(t for t in range(1 << (width - 1), 1 << width)
               if t != taps and period(width, t) == (1 << width) - 1)
    a, b, sa, sb = [], [], 1, (1 << (width - 1)) | 0x5A
    for _ in range(n):
        sa, sb = step(sa, width, taps), step(sb, width, alt)
        a.append(sa)
        b.append(sb)
    return np.array(a), np.array(b)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--width", type=int, default=8)
    ap.add_argument("--taps", type=lambda x: int(x, 0), default=None)
    ap.add_argument("--out", default=str(ROOT / "docs" / "img" / "correlation.png"))
    a = ap.parse_args()
    if a.width > 12:
        ap.error("use --width 12 or less: the script walks the full period")
    w = a.width
    taps = a.taps if a.taps is not None else taps_mask(w)
    levels = np.arange(1, 16) * (1 << w) // 16          # 15 values of x from 1/16 to 15/16
    rots = list(range(w))

    mean_scc = {m: [] for m in (2, 4, 8)}
    max_scc = {m: [] for m in (2, 4, 8)}
    err01 = []
    for rot in rots:
        for m in (2, 4, 8):
            R = words_over_period(w, m, taps, rot)
            per_pair = [scc_matrix(R[:, i], R[:, j], levels) for i, j in itertools.combinations(range(m), 2)]
            mean_scc[m].append(float(np.mean([p.mean() for p in per_pair])))
            max_scc[m].append(float(np.max([p.mean() for p in per_pair])))
            if m == 2:
                err01.append(and_error(R[:, 0], R[:, 1], levels, w))
    ia, ib = independent_pair(w, taps, (1 << w) - 1)
    ref_scc = float(scc_matrix(ia, ib, levels).mean())
    ref_err = and_error(ia, ib, levels, w)

    print(f"WIDTH={w} TAPS=0x{taps:X}, streams of {(1 << w) - 1} bits, x and y in 1/16 .. 15/16")
    print("| ROT | mean SCC, 2 words | mean SCC, 4 words (worst pair) | mean SCC, 8 words (worst pair) "
          "| AND error, words 0 and 1 |")
    print("|--:|--:|--:|--:|--:|")
    for i, rot in enumerate(rots):
        print(f"| {rot} | {mean_scc[2][i]:.3f} | {mean_scc[4][i]:.3f} ({max_scc[4][i]:.2f}) "
              f"| {mean_scc[8][i]:.3f} ({max_scc[8][i]:.2f}) | {err01[i]:.2f} % |")
    print(f"| two independent LFSRs | {ref_scc:.3f} | | | {ref_err:.2f} % |")

    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig, axes = plt.subplots(1, 2, figsize=(11, 4.2))
    ax = axes[0]
    for m, col in ((2, BLUE), (4, ORANGE), (8, AQUA)):
        ax.plot(rots, mean_scc[m], color=col, linewidth=2, marker="o", markersize=5, label=f"WORDS = {m}")
    ax.axhline(ref_scc, color=REF, linewidth=1.5, linestyle="--", label="two independent LFSRs")
    ax.set_title("Mean |SCC| between output words (0 = uncorrelated)", loc="left", fontsize=11, color=INK)
    ax.set_ylim(0, 1)
    ax.legend(frameon=False, fontsize=9, labelcolor=INK2, loc="upper center")
    ax = axes[1]
    ax.plot(rots, err01, color=BLUE, linewidth=2, marker="o", markersize=5)
    ax.axhline(ref_err, color=REF, linewidth=1.5, linestyle="--")
    ax.text(rots[0] - 0.2, ref_err * 0.97, "two independent LFSRs", ha="left", va="top", fontsize=9, color=INK2)
    ax.set_title("SC multiply error, words 0 and 1 (% of full scale)", loc="left", fontsize=11, color=INK)
    ax.set_ylim(0, None)
    for ax in axes:
        ax.set_xlabel("ROT (word k rotated left by k*ROT bits)", fontsize=10, color=INK2)
        ax.set_xticks(rots)
        ax.grid(axis="y", color=GRID, linewidth=0.8)
        ax.set_axisbelow(True)
        for s in ("top", "right"):
            ax.spines[s].set_visible(False)
        for s in ("left", "bottom"):
            ax.spines[s].set_color(GRID)
        ax.tick_params(colors=INK2, labelsize=9)
    fig.suptitle(f"{w}-bit LFSR (taps 0x{taps:X}), {(1 << w) - 1}-bit streams", fontsize=10, color=INK2,
                 x=0.01, ha="left", y=0.99)
    fig.tight_layout()
    out = pathlib.Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out, dpi=150)
    print(f"wrote {out}")


if __name__ == "__main__":
    main()
