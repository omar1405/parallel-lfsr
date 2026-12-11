# parallel-lfsr: simulation, lint, tests, open-source synthesis and plots.
# Needs python3 (numpy, matplotlib, pytest), iverilog/vvp, verilator and,
# for `make synth`, yosys. The OSS CAD Suite has all the tools.
# On Windows use: make PY=python

PY      ?= python3
RTL     := rtl/parallel_lfsr.v
WORDS   ?= 4
ROT     ?= 0

.PHONY: all sim lint test synth plots ppa-report clean
all: lint sim test

sim:             ## replay model vectors on the RTL for several WIDTH:WORDS:TAPS[:ROT]
	$(PY) scripts/run_sim.py

lint:
	verilator --lint-only -Wall $(RTL) --top-module parallel_lfsr

test:            ## model tests, plus an RTL check when iverilog is installed
	$(PY) -m pytest -q tests

synth:           ## generic Yosys synthesis of the 8-bit default with WORDS and ROT
	yosys -q -p "read_verilog $(RTL); chparam -set WORDS $(WORDS) -set ROT $(ROT) parallel_lfsr; \
	             synth -top parallel_lfsr; tee -o build/yosys_stat.txt stat"
	@cat build/yosys_stat.txt

plots:           ## docs/img/correlation.png and the correlation table
	$(PY) scripts/plot_sequence.py

ppa-report:      ## README table and docs/img/ppa.png from ppa/results/*.csv
	$(PY) scripts/ppa_report.py

clean:
	rm -rf build
