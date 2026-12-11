#!/usr/bin/env python3
"""Bit-accurate Python model of rtl/parallel_lfsr.v.

Used three ways:
  * as a library by the tests and plotting scripts,
  * `python scripts/lfsr_model.py vectors ...` writes a stimulus/expected file
    that tb/tb_parallel_lfsr.v replays and checks cycle by cycle,
  * `python scripts/lfsr_model.py taps` prints the maximal-length tap table.
"""
from __future__ import annotations

import argparse
import random
import sys

# Maximal-length taps (XAPP052, Table 3), 1-indexed tap positions; WIDTH is the
# oldest bit. Converted to a mask with bit (t-1) set for every tap t.
XAPP052_TAPS = {
    3: (3, 2), 4: (4, 3), 5: (5, 3), 6: (6, 5), 7: (7, 6), 8: (8, 6, 5, 4),
    9: (9, 5), 10: (10, 7), 11: (11, 9), 12: (12, 6, 4, 1), 13: (13, 4, 3, 1),
    14: (14, 5, 3, 1), 15: (15, 14), 16: (16, 15, 13, 4), 17: (17, 14),
    18: (18, 11), 19: (19, 6, 2, 1), 20: (20, 17), 21: (21, 19), 22: (22, 21),
    23: (23, 18), 24: (24, 23, 22, 17), 25: (25, 22), 26: (26, 6, 2, 1),
    27: (27, 5, 2, 1), 28: (28, 25), 29: (29, 27), 30: (30, 6, 4, 1),
    31: (31, 28), 32: (32, 22, 2, 1),
}


def taps_mask(width: int) -> int:
    return sum(1 << (t - 1) for t in XAPP052_TAPS[width])


def step(state: int, width: int, taps: int) -> int:
    """One shift of the Fibonacci LFSR, exactly as lfsr_step() in the RTL."""
    fb = bin(state & taps).count("1") & 1
    return ((state << 1) | fb) & ((1 << width) - 1)


def rotl(v: int, r: int, width: int) -> int:
    if r == 0:
        return v
    mask = (1 << width) - 1
    return ((v << r) | (v >> (width - r))) & mask


class ParallelLFSR:
    """Cycle model of parallel_lfsr: WORDS registered words of WIDTH bits."""

    def __init__(self, width: int, words: int, taps: int, seed: int, rot: int = 0):
        if seed == 0:
            raise ValueError("seed must be non-zero")
        if not (taps >> (width - 1)) & 1:
            raise ValueError("taps must include bit WIDTH-1")
        self.width, self.words, self.taps, self.rot = width, words, taps, rot
        self.reset_seed = seed
        self.reset()

    def _chain(self, first: int) -> list[int]:
        out = [first]
        for _ in range(1, self.words):
            out.append(step(out[-1], self.width, self.taps))
        return out

    def reset(self) -> None:
        self.q = self._chain(self.reset_seed)

    def clock(self, en: int, load: int, seed: int) -> None:
        if load:
            self.q = self._chain(seed)
        elif en:
            self.q = self._chain(step(self.q[-1], self.width, self.taps))

    @property
    def words_out(self) -> list[int]:
        """Output words after the optional rotation (word k by k*ROT bits)."""
        return [rotl(w, (k * self.rot) % self.width, self.width) for k, w in enumerate(self.q)]

    @property
    def rnd(self) -> int:
        """Packed output bus, word k at bits [k*WIDTH +: WIDTH]."""
        return sum(w << (k * self.width) for k, w in enumerate(self.words_out))


def period(width: int, taps: int, seed: int = 1) -> int:
    s, n = step(seed, width, taps), 1
    while s != seed:
        s, n = step(s, width, taps), n + 1
        if n > (1 << width):
            return -1
    return n


def write_vectors(path: str, width: int, words: int, taps: int, seed: int,
                  cycles: int, rng_seed: int, rot: int = 0) -> None:
    """One line per clock: en load seed expected_rnd (hex)."""
    rng = random.Random(rng_seed)
    m = ParallelLFSR(width, words, taps, seed, rot)
    hexw = (width * words + 3) // 4
    seedw = (width + 3) // 4
    with open(path, "w") as f:
        for c in range(cycles):
            en = 1 if rng.random() < 0.85 else 0
            load = 1 if rng.random() < 0.03 else 0
            new_seed = rng.randrange(1, 1 << width)
            m.clock(en, load, new_seed)
            f.write(f"{en} {load} {new_seed:0{seedw}x} {m.rnd:0{hexw}x}\n")


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest="cmd", required=True)

    v = sub.add_parser("vectors", help="write TB vectors")
    v.add_argument("--width", type=int, default=8)
    v.add_argument("--words", type=int, default=4)
    v.add_argument("--taps", type=lambda x: int(x, 0), default=None)
    v.add_argument("--seed", type=lambda x: int(x, 0), default=0xC3)
    v.add_argument("--cycles", type=int, default=2000)
    v.add_argument("--rng-seed", type=int, default=1)
    v.add_argument("--rot", type=int, default=0)
    v.add_argument("-o", "--out", required=True)

    t = sub.add_parser("taps", help="print maximal tap masks")
    t.add_argument("--check-up-to", type=int, default=16,
                   help="verify the full period for widths up to this value")

    a = p.parse_args(argv)
    if a.cmd == "vectors":
        taps = a.taps if a.taps is not None else taps_mask(a.width)
        write_vectors(a.out, a.width, a.words, taps, a.seed, a.cycles, a.rng_seed, a.rot)
        return 0
    print("| WIDTH | TAPS (hex) | taps | period checked |")
    print("|---:|---:|---|---|")
    for w, tp in XAPP052_TAPS.items():
        mask = taps_mask(w)
        chk = ""
        if w <= a.check_up_to:
            ok = period(w, mask) == (1 << w) - 1
            chk = "2^%d-1 ok" % w if ok else "FAIL"
        print(f"| {w} | `{w}'h{mask:X}` | {','.join(map(str, tp))} | {chk} |")
    return 0


if __name__ == "__main__":
    sys.exit(main())
