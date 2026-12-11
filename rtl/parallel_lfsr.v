// SPDX-License-Identifier: MIT
// -----------------------------------------------------------------------------
// parallel_lfsr
//   Generates WORDS pseudo-random words of WIDTH bits on every clock cycle.
//
//   The core is one XOR Fibonacci LFSR whose next-state logic is unrolled WORDS
//   times. Word k on the output is the LFSR state k+1 steps after the state
//   held by word WORDS-1 on the previous cycle, so the outputs walk through the
//   maximal-length sequence WORDS states per cycle with no gaps and no repeats
//   until the full period (2^WIDTH - 1 states) is used.
//
//   Step function (one LFSR shift):
//       fb        = ^(state & TAPS)
//       state'    = {state[WIDTH-2:0], fb}
//   TAPS bit t-1 set  <=>  the tap at position t (1 = newest bit, WIDTH = oldest)
//   is part of the feedback. TAPS[WIDTH-1] must be 1. See README for a table
//   of maximal-length masks for WIDTH = 3..32.
//
//   Author : Omar Elsayed. First version 2023 (BEng FYP, UTM); revised 2026.
// -----------------------------------------------------------------------------
`timescale 1ns / 1ps
`default_nettype none

module parallel_lfsr #(
    parameter integer        WIDTH = 8,          // bits per word, >= 2
    parameter integer        WORDS = 4,          // words per cycle, >= 1
    parameter [WIDTH-1:0]    TAPS  = 8'h8E,      // feedback mask (x^8+x^4+x^3+x^2+1)
    parameter [WIDTH-1:0]    SEED  = 8'hC3,      // reset state, must be non-zero
    parameter integer        ROT   = 0           // word k is rotated left by k*ROT bits
) (
    input  wire                    clk,
    input  wire                    rst_n,         // asynchronous, active low
    input  wire                    en,            // advance WORDS states this cycle
    input  wire                    load,          // restart the sequence from seed
    input  wire [WIDTH-1:0]        seed,          // must be non-zero when load = 1
    output wire [WORDS*WIDTH-1:0]  rnd            // word k = rnd[k*WIDTH +: WIDTH]
);

    // ------------------------------------------------------------------------
    // Elaboration-time checks, simulation only.
    // ------------------------------------------------------------------------
    `ifndef SYNTHESIS  // simulation-only checks
    initial begin
        if (WIDTH < 2)           $display("parallel_lfsr: ERROR WIDTH must be >= 2");
        if (WORDS < 1)           $display("parallel_lfsr: ERROR WORDS must be >= 1");
        if (TAPS[WIDTH-1] != 1)  $display("parallel_lfsr: ERROR TAPS[WIDTH-1] must be 1");
        if (SEED == 0)           $display("parallel_lfsr: ERROR SEED must be non-zero");
    end
    `endif

    // One LFSR step, used WORDS times below.
    function [WIDTH-1:0] lfsr_step;
        input [WIDTH-1:0] s;
        begin
            lfsr_step = {s[WIDTH-2:0], ^(s & TAPS)};
        end
    endfunction

    function [WIDTH-1:0] rotl;
        input [WIDTH-1:0] v;
        input integer     r;
        begin
            rotl = (r == 0) ? v : ((v << r) | (v >> (WIDTH - r)));
        end
    endfunction

    reg  [WIDTH-1:0] word_q [0:WORDS-1];   // registered output words
    /* verilator lint_off UNOPTFLAT */   // a chain through an array, not a loop
    wire [WIDTH-1:0] chain  [0:WORDS-1];   // next value of each word
    /* verilator lint_on UNOPTFLAT */

    // The last word of this cycle is the base state for the next cycle.
    // On load, word 0 becomes the seed itself and the rest follow from it.
    assign chain[0] = load ? seed : lfsr_step(word_q[WORDS-1]);

    genvar k;
    generate
        for (k = 1; k < WORDS; k = k + 1) begin : g_chain
            assign chain[k] = lfsr_step(chain[k-1]);
        end

        for (k = 0; k < WORDS; k = k + 1) begin : g_regs
            always @(posedge clk or negedge rst_n) begin
                if (!rst_n)
                    word_q[k] <= reset_word(k);
                else if (en || load)
                    word_q[k] <= chain[k];
            end
            // Optional output rotation (wiring only). Consecutive Fibonacci
            // states are 1-bit shifts of each other, so unrotated words are
            // strongly correlated; rotating word k by k*ROT bits breaks that
            // alignment at zero cost (see README, "Correlation").
            assign rnd[k*WIDTH +: WIDTH] = rotl(word_q[k], (k * ROT) % WIDTH);
        end
    endgenerate

    // After reset, word k holds SEED advanced k steps: the same state that a
    // load of SEED produces.
    /* verilator lint_off BLKSEQ */
    function [WIDTH-1:0] reset_word;
        input integer idx;
        integer i;
        reg [WIDTH-1:0] s;
        begin
            s = SEED;
            for (i = 0; i < idx; i = i + 1)
                s = lfsr_step(s);
            reset_word = s;
        end
    endfunction
    /* verilator lint_on BLKSEQ */

endmodule

`default_nettype wire
