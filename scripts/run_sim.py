#!/usr/bin/env python3
"""Run the self-checking testbench for a list of WIDTH:WORDS:TAPS configs.

Usage: python scripts/run_sim.py 8:4:8E 16:8:D008 ...
Exits non-zero if any configuration fails.
"""
import pathlib
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import lfsr_model  # noqa: E402

DEFAULT = ["8:1:8E", "8:4:8E", "8:16:B8", "16:8:D008", "32:4:80200003", "5:3:14",
           "8:8:B8:3", "16:4:D008:5"]   # WIDTH:WORDS:TAPS[:ROT]


def run(cfg: str, build: pathlib.Path) -> bool:
    parts = cfg.split(":")
    w, m, t = parts[:3]
    rot = int(parts[3]) if len(parts) > 3 else 0
    w, m, taps = int(w), int(m), int(t, 16)
    tag = f"{w}x{m}r{rot}"
    vec = build / f"vec_{tag}.txt"
    lfsr_model.write_vectors(str(vec), w, m, taps, 1, 3000, rng_seed=w * 131 + m, rot=rot)
    vvp = build / f"tb_{tag}.vvp"
    top = "tb_parallel_lfsr"
    cmd = ["iverilog", "-g2005", "-o", str(vvp),
           f"-P{top}.WIDTH={w}", f"-P{top}.WORDS={m}",
           f"-P{top}.TAPS={w}'h{t}", f"-P{top}.SEED=1", f"-P{top}.ROT={rot}",
           f'-P{top}.VECTORS="{vec.as_posix()}"',
           str(ROOT / "rtl/parallel_lfsr.v"), str(ROOT / "tb/tb_parallel_lfsr.v")]
    subprocess.run(cmd, check=True)
    out = subprocess.run(["vvp", "-n", str(vvp)], capture_output=True, text=True).stdout
    (build / f"sim_{tag}.log").write_text(out)
    status = [l for l in out.splitlines() if l.startswith(("PASS", "FAIL", "MISMATCH"))]
    print(f"[{cfg:>16}] " + (status[-1] if status else "no result"))
    return any(l.startswith("PASS") for l in status)


def main() -> int:
    build = ROOT / "build"
    build.mkdir(exist_ok=True)
    cfgs = sys.argv[1:] or DEFAULT
    ok = all([run(c, build) for c in cfgs])
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
