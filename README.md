# Parallel LFSR: many random words per clock

[![ci](https://github.com/omar1405/parallel-lfsr/actions/workflows/ci.yml/badge.svg)](https://github.com/omar1405/parallel-lfsr/actions/workflows/ci.yml) ![Verilog-2005](https://img.shields.io/badge/Verilog-2005-blue) ![License: MIT](https://img.shields.io/badge/license-MIT-green)

A parameterized Verilog generator that outputs `WORDS` pseudo-random words of
`WIDTH` bits on every clock cycle. All words come from one maximal-length XOR
Fibonacci LFSR whose next-state logic is unrolled `WORDS` times. It was written to
feed the stochastic number generators of a stochastic-computing image filter,
which need many random numbers per cycle.

![Block diagram](docs/img/architecture.png)

## Features

- Any width from 2 bits up and any number of words per cycle, with a
  configurable feedback polynomial and reset seed.
- The outputs walk through the full sequence of 2^`WIDTH` − 1 states, `WORDS`
  states per cycle, with no gaps and no repeats until the period ends.
- Costs only `WIDTH + WORDS − 1` flip-flops, not `WIDTH × WORDS` (see
  [Hardware cost](#hardware-cost)).
- An optional output rotation (`ROT`) that removes most of the correlation
  between words, using wires only (see [Correlation](#correlation-and-the-rot-parameter)).
- Enable and synchronous seed load. Plain Verilog-2005, lint-clean under
  Verilator `-Wall`.
- A bit-accurate Python model, a self-checking testbench, and post-route PPA on
  AMD UltraScale+, Altera Agilex 3 and ASAP7.

## How it works

One LFSR step is a shift with XOR feedback:

```
step(s) = {s[WIDTH-2:0], ^(s & TAPS)}
```

The module chains `WORDS` copies of `step`. On each enabled clock, word 0
becomes one step after the last word of the previous cycle, word 1 one step after
word 0, and so on. So the words are consecutive states of a single LFSR, and the
last word seeds the next cycle. On `load`, word 0 takes the new seed and the other
words follow from it. After reset the words hold `SEED` and the `WORDS − 1` states
after it, which is the same state that a `load` of `SEED` produces.

### Hardware cost

Consecutive Fibonacci states are 1-bit shifts of each other: word *k*+1 holds
bits `WIDTH−2..0` of word *k*, plus one new feedback bit. Synthesis tools find
these duplicate registers and merge them, so only `WIDTH + WORDS − 1` flip-flops
remain. With Yosys, an 8-bit LFSR keeps 8, 11 and 23 flip-flops for 1, 4 and 16
words. The logic grows by about one XOR tree per word.

### Correlation and the ROT parameter

The shift relation that saves flip-flops also makes the words strongly
correlated, which matters when they drive stochastic number generators. In
stochastic computing (SC), a value *x* becomes a bitstream by comparing a random
word with *x* on every clock, and an AND gate multiplies two such streams. The
product is only right when the two streams are uncorrelated.

With `ROT > 0`, word *k* is rotated left by *k* × `ROT` bits before it leaves the
module. The rotation is wiring only, so it costs no gates and no timing.
[`scripts/plot_sequence.py`](scripts/plot_sequence.py) measures the
stochastic-computing correlation (SCC, from Alaghi and Hayes, 2013) between the
words of an 8-bit LFSR over its full 255-cycle period, and the error of an SC
multiplication of words 0 and 1. The reference is two separate LFSRs with
different polynomials.

![Correlation between words against ROT](docs/img/correlation.png)

| `ROT` | mean \|SCC\|, 2 words | mean \|SCC\|, 4 words (worst pair) | mean \|SCC\|, 8 words (worst pair) | SC multiply error, words 0 and 1 |
|--:|--:|--:|--:|--:|
| 0 | 0.650 | 0.476 (0.65) | 0.282 (0.65) | 4.43 % |
| 1 | 0.369 | 0.199 (0.37) | 0.156 (0.40) | 2.05 % |
| 2 | 0.169 | 0.162 (0.37) | 0.187 (0.65) | 0.87 % |
| 3 | **0.028** | 0.208 (1.00) | 0.225 (1.00) | **0.29 %** |
| 4 | **0.028** | 0.165 (0.37) | 0.183 (0.65) | **0.29 %** |
| 5 | 0.106 | 0.168 (0.37) | 0.218 (0.99) | 0.45 % |
| 6 | 0.227 | 0.320 (0.65) | 0.221 (0.65) | 0.97 % |
| 7 | 0.403 | 0.531 (0.96) | 0.721 (1.00) | 2.12 % |
| two independent LFSRs | 0.169 | | | 1.38 % |

What the measurement shows:

- Without rotation, two consecutive words give an SC multiplication error of
  4.4 %, three times worse than two independent LFSRs.
- For two 8-bit words, `ROT` = 3 or 4 brings the correlation close to zero and the error down to 0.29 %. That is better than two independent LFSRs,
  for no extra hardware.
- With more words, some pairs stay correlated whatever the rotation. When
  *k* × (`ROT` + 1) is a multiple of `WIDTH` for some word distance *k*, the
  rotation undoes the shift, and those two words carry the same bits (worst pair
  1.00). Avoid those values, and run `make plots` with your width to choose `ROT`.

## Interface

### Parameters

| Parameter | Default | Description |
|---|---|---|
| `WIDTH` | 8 | Bits per word, 2 or more. |
| `WORDS` | 4 | Words per clock cycle, 1 or more. |
| `TAPS` | `8'h8E` | Feedback mask: bit *t*−1 is set when tap *t* is in the polynomial. `TAPS[WIDTH−1]` must be 1. |
| `SEED` | `8'hC3` | Reset state. Must not be zero. |
| `ROT` | 0 | Word *k* is rotated left by *k* × `ROT` bits. |

### Ports

| Port | Direction | Width | Description |
|---|---|---|---|
| `clk` | in | 1 | Clock. |
| `rst_n` | in | 1 | Asynchronous reset, active low. |
| `en` | in | 1 | Advance by `WORDS` states on this clock. |
| `load` | in | 1 | Restart the sequence from `seed` on this clock. Takes priority over `en`. |
| `seed` | in | `WIDTH` | New seed. Must not be zero when `load` is 1. |
| `rnd` | out | `WORDS × WIDTH` | Word *k* is `rnd[k*WIDTH +: WIDTH]`. Registered. |

### Example

```verilog
// 4 random bytes per clock for 4 stochastic number generators.
parallel_lfsr #(
    .WIDTH(8), .WORDS(4), .TAPS(8'hB8), .SEED(8'h01), .ROT(2)
) u_rng (
    .clk(clk), .rst_n(rst_n),
    .en(1'b1), .load(1'b0), .seed(8'h00),
    .rnd(rnd)                    // [31:0]
);
```

### Maximal-length taps

These masks come from Xilinx application note XAPP052 (Table 3). Run
`python scripts/lfsr_model.py taps --check-up-to 20` to print the table and check
the full period of every width up to 20 bits.

| `WIDTH` | `TAPS` | Taps | `WIDTH` | `TAPS` | Taps |
|--:|--:|---|--:|--:|---|
| 3 | `3'h6` | 3,2 | 18 | `18'h20400` | 18,11 |
| 4 | `4'hC` | 4,3 | 19 | `19'h40023` | 19,6,2,1 |
| 5 | `5'h14` | 5,3 | 20 | `20'h90000` | 20,17 |
| 6 | `6'h30` | 6,5 | 21 | `21'h140000` | 21,19 |
| 7 | `7'h60` | 7,6 | 22 | `22'h300000` | 22,21 |
| 8 | `8'hB8` | 8,6,5,4 | 23 | `23'h420000` | 23,18 |
| 9 | `9'h110` | 9,5 | 24 | `24'hE10000` | 24,23,22,17 |
| 10 | `10'h240` | 10,7 | 25 | `25'h1200000` | 25,22 |
| 11 | `11'h500` | 11,9 | 26 | `26'h2000023` | 26,6,2,1 |
| 12 | `12'h829` | 12,6,4,1 | 27 | `27'h4000013` | 27,5,2,1 |
| 13 | `13'h100D` | 13,4,3,1 | 28 | `28'h9000000` | 28,25 |
| 14 | `14'h2015` | 14,5,3,1 | 29 | `29'h14000000` | 29,27 |
| 15 | `15'h6000` | 15,14 | 30 | `30'h20000029` | 30,6,4,1 |
| 16 | `16'hD008` | 16,15,13,4 | 31 | `31'h48000000` | 31,28 |
| 17 | `17'h12000` | 17,14 | 32 | `32'h80200003` | 32,22,2,1 |

The module default `8'h8E` (x^8 + x^4 + x^3 + x^2 + 1) is also maximal.

## Results

Post-route FPGA and post-synthesis ASIC results for the configurations in
[`ppa/configs.txt`](ppa/configs.txt) (`wW_mM` = `WIDTH` W, `WORDS` M), produced by
the scripts in [`ppa/`](ppa/) on the CMC Microsystems VCAD cloud.

![PPA summary](docs/img/ppa.png)

<!-- PPA-TABLE:BEGIN -->
| Config | Parameters | Vivado LUT | Vivado FF | Vivado Fmax (MHz) | Agilex 3 ALM | Agilex 3 FF | Agilex 3 Fmax (MHz) | ASAP7 area (µm²) | ASAP7 Fmax (MHz) | ASAP7 power (µW) |
|---|---|--:|--:|--:|--:|--:|--:|--:|--:|--:|
| `w8_m1` | WIDTH=8, WORDS=1, TAPS=8'hB8, SEED=8'h1 | 6 | 8 | 930 | 16 | 8 | 293 | 5.2 | 4,501 | 52.2 |
| `w8_m4` | WIDTH=8, WORDS=4, TAPS=8'hB8, SEED=8'h1 | 12 | 11 | 930 | 36 | 32 | 279 | 8.0 | 4,160 | 80.6 |
| `w8_m16` | WIDTH=8, WORDS=16, TAPS=8'hB8, SEED=8'h1 | 28 | 23 | 930 | 125 | 130 | 269 | 19.0 | 4,003 | 195.4 |
| `w8_m64` | WIDTH=8, WORDS=64, TAPS=8'hB8, SEED=8'h1 | 84 | 71 | 930 | 471 | 515 | 211 | 56.1 | 4,000 | 635.9 |
| `w16_m1` | WIDTH=16, WORDS=1, TAPS=16'hD008, SEED=16'h1 | 10 | 16 | 930 | 28 | 16 | 278 | 10.0 | 4,269 | 102.3 |
| `w16_m4` | WIDTH=16, WORDS=4, TAPS=16'hD008, SEED=16'h1 | 14 | 19 | 930 | 65 | 64 | 285 | 13.1 | 4,096 | 133.1 |
| `w16_m16` | WIDTH=16, WORDS=16, TAPS=16'hD008, SEED=16'h1 | 30 | 31 | 826 | 236 | 258 | 274 | 31.5 | 3,958 | 312.0 |
| `w16_m64` | WIDTH=16, WORDS=64, TAPS=16'hD008, SEED=16'h1 | 106 | 79 | 718 | 948 | 1,025 | 216 | 85.8 | 3,514 | 995.4 |
| `w32_m1` | WIDTH=32, WORDS=1, TAPS=32'h80200003, SEED=32'h1 | 18 | 32 | 930 | 52 | 32 | 281 | 19.7 | 4,349 | 201.5 |
| `w32_m4` | WIDTH=32, WORDS=4, TAPS=32'h80200003, SEED=32'h1 | 21 | 35 | 930 | 127 | 128 | 279 | 23.3 | 4,038 | 242.5 |
| `w32_m16` | WIDTH=32, WORDS=16, TAPS=32'h80200003, SEED=32'h1 | 46 | 47 | 716 | 458 | 515 | 273 | 45.9 | 3,904 | 483.9 |
| `w32_m64` | WIDTH=32, WORDS=64, TAPS=32'h80200003, SEED=32'h1 | 169 | 95 | 705 | 1,880 | 2,056 | 218 | 129.7 | 3,192 | 1,565.0 |

- **Vivado**: Vivado 2025.2, part `xczu7ev-ffvc1156-2-e`, out-of-context, placed and routed. Fmax = 1 / (clock period − WNS), capped by the clock pulse-width limit.
- **Agilex 3**: Quartus Pro 26.1.0 Build 110, part `A3CU135BB23CE6S`, all ports except the clock as virtual pins, restricted Fmax from the timing analyzer.
- **ASAP7**: Design Compiler `compile_ultra`, ASAP7 7.5T RVT TT 0.7V 25C predictive 7 nm library. Synthesis only (no placement or wires), so the Fmax is optimistic. Power uses the tool's default switching activity, so treat it as a relative figure.
- n/a means the run is missing or failed. Raw reports stay on the VM; the CSV files are in [`ppa/results/`](ppa/results/).
<!-- PPA-TABLE:END -->

## Verification

- [`scripts/lfsr_model.py`](scripts/lfsr_model.py) is a bit-accurate model of the
  module. It writes a vector file with random `en`, `load` and `seed` values and
  the expected `rnd` after every clock.
- [`tb/tb_parallel_lfsr.v`](tb/tb_parallel_lfsr.v) replays that file and compares
  `rnd` on every cycle (3,000 cycles per configuration).
- `make sim` runs eight configurations, from 5 bits × 3 words to 32 bits × 4
  words, with and without rotation. A test with wrong taps in the vectors fails
  with 1,985 mismatches, so the check does catch errors.
- `make test` runs 26 pytest cases: maximal periods for 3 to 14 bits, words equal
  to consecutive states of a serial LFSR, enable, load, rotation, and the RTL
  replay.

## Getting started

You need Python 3.10 or later with `numpy`, `matplotlib` and `pytest`,
[Icarus Verilog](https://github.com/steveicarus/iverilog) 12, and
[Verilator](https://www.veripool.org/verilator/) 5. `make synth` also needs
[Yosys](https://github.com/YosysHQ/yosys). The
[OSS CAD Suite](https://github.com/YosysHQ/oss-cad-suite-build) has all of them.

```bash
git clone https://github.com/omar1405/parallel-lfsr.git
cd parallel-lfsr
pip install numpy matplotlib pytest
make lint sim test
make synth WORDS=16          # flip-flop and gate count from Yosys
make plots                   # docs/img/correlation.png
```

On Windows, run the scripts directly, for example `python scripts/run_sim.py`.

## Repository layout

```
rtl/        parallel_lfsr.v
tb/         self-checking testbench (replays model vectors)
scripts/    Python model, simulation runner, correlation study, PPA report
tests/      pytest suite
ppa/        Vivado, Quartus and Design Compiler scripts, parsed results
docs/img/   diagrams and plots used in this README
```

## History

I wrote the first version in 2023 for my BEng final-year project at Universiti
Teknologi Malaysia, where it drove the stochastic number generators of a
stochastic-computing Sobel edge detector
([stochastic-sobel-edge-detection](https://github.com/omar1405/stochastic-sobel-edge-detection)).
I published it in 2024 as `Parallel_Fibonacci_LFSR`; that version is still in
this repository under the tag
[`v1.0-utm-2024`](https://github.com/omar1405/parallel-lfsr/tree/v1.0-utm-2024).

The 2026 revision renames the ports and parameters, adds the rotation option, the
model-driven testbench, the correlation study and the PPA flow. See
[CHANGELOG.md](CHANGELOG.md).

## References

- P. Alfke, "Efficient Shift Registers, LFSR Counters, and Long Pseudo-Random
  Sequence Generators", Xilinx XAPP052, 1996.
- A. Alaghi and J. P. Hayes, "Exploiting correlation in stochastic circuit design",
  ICCD 2013 (definition of SCC).
- H. Ichihara et al., "Compact and accurate stochastic circuits with shared random
  number sources", ICCD 2014 (sharing one LFSR through rotated outputs).

## License

MIT. See [LICENSE](LICENSE).

---

Omar Elsayed · [omarelsayed1.com](https://omarelsayed1.com)
