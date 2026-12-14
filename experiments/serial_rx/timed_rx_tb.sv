`timescale 1ns/1ps
module timed_rx_tb;
    wire discard = 1'b0;
    reg clk = 0, rst_n = 0, enable = 0, pin_sample = 0, take = 0, idle_level = 0;
    reg [15:0] bit_ticks;
    reg [2:0] width_minus_one;
    wire [1:0] count;
    wire [7:0] data;
    wire framing_error, overrun, valid;

    timed_rx dut (.*);

    integer fd, result, cycle = 0;
    integer reset, active, pin, pop, ticks, width, idle;
    integer want_count, want_data, want_frame, want_overrun, want_pop;

    initial begin
        fd = $fopen("vectors.txt", "r");
        if (fd == 0) $fatal(1, "Could not open vectors.txt");
        while (!$feof(fd)) begin
            result = $fscanf(fd, "%d %d %d %d %d %d %d %d %d %d %d %d\n",
                             reset, active, pin, pop, ticks, width, idle,
                             want_count, want_data, want_frame, want_overrun, want_pop);
            if (result != 12) $fatal(1, "Bad stimulus at cycle %0d", cycle + 1);
            cycle = cycle + 1;
            rst_n = reset == 0;
            enable = active != 0;
            pin_sample = pin != 0;
            take = pop != 0;
            bit_ticks = ticks[15:0];
            width_minus_one = width[2:0];
            idle_level = idle != 0;
            #1;
            if (take && enable && rst_n) begin
                if (valid != (want_pop >= 0) || (valid && data != want_pop[7:0]))
                    $fatal(1, "Mismatch at cycle %0d when reading FIFO", cycle);
            end
            clk = 1;
            #1;
            if (count != want_count[1:0] || valid != (want_count != 0) ||
                (valid && data != want_data[7:0]) ||
                framing_error != (want_frame != 0) || overrun != (want_overrun != 0))
                $fatal(1, "Mismatch at cycle %0d: FIFO %0d, data %02x, framing/overrun %b%b",
                       cycle, count, data, framing_error, overrun);
            clk = 0;
        end
        $display("PASS timed receiver RTL, %0d cycles", cycle);
        $finish;
    end
endmodule
