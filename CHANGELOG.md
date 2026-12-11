# Changelog

## 2.0.0 (2026)

- Renamed the repository from `Parallel_Fibonacci_LFSR` to `parallel-lfsr`.
- New port and parameter names: `clk`, `rst_n`, `en`, `load`, `seed`, `rnd`;
  `WIDTH`, `WORDS`, `TAPS`, `SEED`. Reset now leaves the same state as a load of
  `SEED`.
- Added `ROT`, a zero-cost output rotation that decorrelates the words, and a
  study of its effect (`scripts/plot_sequence.py`).
- Added a bit-accurate Python model, a testbench that replays model vectors,
  pytest tests, a Verilator lint, CI, a table of maximal taps for 3 to 32 bits,
  and Vivado, Quartus and Design Compiler PPA scripts.

## 1.0.0 (2024)

- First public version, from my 2023 BEng final-year project at Universiti
  Teknologi Malaysia. Parameters `LFSR_N`, `LFSR_M`, `LFSR_P`, `LFSR_R`.
