"""Tests for the Python model and, if Icarus Verilog is installed, the RTL."""
import pathlib
import shutil
import subprocess
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import lfsr_model as L  # noqa: E402


@pytest.mark.parametrize("width", range(3, 15))
def test_xapp052_taps_are_maximal(width):
    assert L.period(width, L.taps_mask(width)) == (1 << width) - 1


def serial(width, taps, seed, n):
    s, out = seed, []
    for _ in range(n):
        s = L.step(s, width, taps)
        out.append(s)
    return out


@pytest.mark.parametrize("width,words", [(8, 1), (8, 4), (5, 3), (16, 7)])
def test_words_are_consecutive_lfsr_states(width, words):
    taps = L.taps_mask(width)
    m = L.ParallelLFSR(width, words, taps, seed=1)
    got = []
    for _ in range(20):
        m.clock(en=1, load=0, seed=1)
        got += m.q
    # The reset state holds states 0..WORDS-1 after the seed (the seed itself first).
    ref = [1] + serial(width, taps, 1, words * 21)
    assert got == ref[words:words * 21]


def test_enable_low_holds_the_state():
    m = L.ParallelLFSR(8, 4, 0x8E, seed=0x5)
    before = list(m.q)
    m.clock(en=0, load=0, seed=0x77)
    assert m.q == before


def test_load_restarts_from_the_new_seed():
    m = L.ParallelLFSR(8, 3, 0x8E, seed=0x5)
    m.clock(en=1, load=1, seed=0x77)
    assert m.q == [0x77] + serial(8, 0x8E, 0x77, 2)


@pytest.mark.parametrize("rot", [0, 1, 3, 7])
def test_rotation_is_a_wire_permutation(rot):
    m = L.ParallelLFSR(8, 4, 0x8E, seed=0x5, rot=rot)
    for _ in range(5):
        m.clock(1, 0, 1)
        for k, w in enumerate(m.words_out):
            assert w == L.rotl(m.q[k], (k * rot) % 8, 8)
            assert bin(w).count("1") == bin(m.q[k]).count("1")


def test_rnd_packs_word_k_at_bit_k_times_width():
    m = L.ParallelLFSR(8, 3, 0x8E, seed=0x5, rot=2)
    for k, w in enumerate(m.words_out):
        assert (m.rnd >> (8 * k)) & 0xFF == w


def test_zero_seed_is_rejected():
    with pytest.raises(ValueError):
        L.ParallelLFSR(8, 2, 0x8E, seed=0)


def test_vector_file_format(tmp_path):
    p = tmp_path / "v.txt"
    L.write_vectors(str(p), 8, 4, 0x8E, 1, cycles=50, rng_seed=3)
    lines = p.read_text().splitlines()
    assert len(lines) == 50
    en, load, seed, rnd = lines[0].split()
    assert en in "01" and load in "01" and len(seed) == 2 and len(rnd) == 8


@pytest.mark.skipif(shutil.which("iverilog") is None, reason="iverilog not on PATH")
def test_rtl_matches_model():
    r = subprocess.run([sys.executable, str(ROOT / "scripts" / "run_sim.py"),
                        "8:4:8E", "5:3:14", "16:4:D008:5"], capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr
