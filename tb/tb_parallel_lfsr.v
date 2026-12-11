// SPDX-License-Identifier: MIT
// Self-checking testbench for parallel_lfsr.
// Replays a vector file written by scripts/lfsr_model.py: each line holds
//   en load seed expected_rnd   (hex)
// and compares the DUT output after every rising edge.
`timescale 1ns / 1ps
`default_nettype none

module tb_parallel_lfsr;
    parameter integer     WIDTH   = 8;
    parameter integer     WORDS   = 4;
    parameter [WIDTH-1:0] TAPS    = 8'h8E;
    parameter [WIDTH-1:0] SEED    = 8'hC3;
    parameter integer     ROT     = 0;
    parameter             VECTORS = "build/vectors.txt";

    reg                    clk = 1'b0;
    reg                    rst_n = 1'b0;
    reg                    en = 1'b0, load = 1'b0;
    reg  [WIDTH-1:0]       seed = {WIDTH{1'b0}};
    wire [WORDS*WIDTH-1:0] rnd;

    parallel_lfsr #(.WIDTH(WIDTH), .WORDS(WORDS), .TAPS(TAPS), .SEED(SEED), .ROT(ROT)) dut (
        .clk(clk), .rst_n(rst_n), .en(en), .load(load), .seed(seed), .rnd(rnd)
    );

    always #5 clk = ~clk;

    integer fd, n, line, errors;
    reg [WORDS*WIDTH-1:0] expected;
    reg                   v_en, v_load;
    reg [WIDTH-1:0]       v_seed;

    initial begin
        errors = 0;
        line   = 0;
        fd = $fopen(VECTORS, "r");
        if (fd == 0) begin
            $display("FAIL: cannot open %0s", VECTORS);
            $finish;
        end
        repeat (2) @(posedge clk);
        #1 rst_n = 1'b1;

        while (!$feof(fd)) begin
            n = $fscanf(fd, "%h %h %h %h\n", v_en, v_load, v_seed, expected);
            if (n == 4) begin
                en = v_en; load = v_load; seed = v_seed;
                @(posedge clk);
                #1;
                line = line + 1;
                if (rnd !== expected) begin
                    errors = errors + 1;
                    if (errors <= 10)
                        $display("MISMATCH line %0d: got %h expected %h", line, rnd, expected);
                end
            end
        end
        $fclose(fd);

        if (errors == 0 && line > 0)
            $display("PASS: %0d cycles, WIDTH=%0d WORDS=%0d", line, WIDTH, WORDS);
        else
            $display("FAIL: %0d errors in %0d cycles", errors, line);
        $finish;
    end
endmodule

`default_nettype wire
