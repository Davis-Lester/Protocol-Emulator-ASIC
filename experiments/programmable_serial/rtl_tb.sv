`timescale 1ns/1ps
`default_nettype none

module packed_serial_tb;
    reg clk = 0, rst_n = 0, request = 0;
    reg [7:0] command, length, pin_in;
    reg [31:0] payload;
    wire [63:0] response;
    wire [7:0] pin_out, pin_oe;
    wire rx_valid, running, fault, tx_ready;
    protocol_core #(.ENABLE_PACKED_SERIAL(1)) engine (
        .clk(clk), .rst_n(rst_n), .request(request), .command(command), .length(length),
        .payload(payload), .response(response), .pin_in(pin_in), .rx_valid(rx_valid),
        .running(running), .fault(fault), .tx_ready(tx_ready), .pin_out(pin_out), .pin_oe(pin_oe)
    );

    reg board_reset_n = 0, ena = 0;
    reg [7:0] ui_in = 8'h04;
    wire [7:0] uo_out, uio_out, uio_oe;
    tt_um_davis_lester_protocol_emulator #(.ENABLE_PACKED_SERIAL(1), .ENABLE_AUTONOMOUS_RX(0)) board (
        .clk(clk), .rst_n(board_reset_n), .ena(ena), .ui_in(ui_in), .uo_out(uo_out),
        .uio_in(8'h04), .uio_out(uio_out), .uio_oe(uio_oe)
    );

    task clocks(input integer n);
        repeat (n) begin
            #1 clk = 1;
            #1 clk = 0;
        end
    endtask

    task spi_byte(input [7:0] outgoing, output reg [7:0] incoming);
        integer i;
        for (i = 7; i >= 0; i = i - 1) begin
            ui_in[1] = outgoing[i];
            clocks(10);
            ui_in[0] = 1;
            clocks(10);
            incoming[i] = uo_out[0];
            ui_in[0] = 0;
        end
    endtask

    task frame(input [7:0] op, input [7:0] n, input [31:0] data,
               input integer return_bytes, input [63:0] expected);
        reg [7:0] incoming;
        reg [63:0] received;
        integer i;
        ui_in[2] = 0;
        clocks(10);
        spi_byte(op, incoming);
        spi_byte(n, incoming);
        for (i = int'(n) - 1; i >= 0; i = i - 1)
            spi_byte(data[i*8 +: 8], incoming);
        received = 0;
        for (i = 0; i < return_bytes; i = i + 1) begin
            spi_byte(0, incoming);
            received = {received[55:0], incoming};
        end
        ui_in[2] = 1;
        clocks(10);
        if (received !== expected)
            $fatal(1, "SPI command %02x: expected %h, got %h", op, expected, received);
    endtask

    typedef struct packed {
        logic [7:0] command;
        logic [7:0] length;
        logic [31:0] payload;
        int reply_length;
        logic [63:0] reply;
    } spi_frame;

    localparam spi_frame FRAMES [0:31] = '{
        '{12, 0, 0, 4, 64'h00020101}, // ISA v1, extension implemented.
        '{13, 3, 1, 2, 64'h0200}, // Bad length.
        '{13, 4, 32'h00020001, 2, 64'h0400}, // Invalid period.
        '{13, 4, 32'h000a0000, 2, 64'h0400}, // Invalid timeout.
        '{12, 0, 0, 4, 64'h00020101},
        '{2, 1, 1, 2, 0}, // Commit a v1 HALT and queue a byte before opting in.
        '{3, 3, 0, 2, 0},
        '{4, 0, 0, 2, 0},
        '{7, 1, 32'hff, 2, 0},
        '{13, 4, 32'h000a0040, 2, 0},
        '{12, 0, 0, 4, 64'h00020201},
        '{0, 0, 0, 8, 64'h0006020800000000}, // Both FIFOs empty.
        '{6, 0, 0, 2, 64'h0300}, // Opt-in invalidated the image.
        '{2, 1, 6, 2, 0},
        '{3, 3, 32'h100800, 2, 0}, // Drive P3 idle.
        '{3, 3, 32'h200808, 2, 0},
        '{3, 3, 32'he6100b, 2, 0}, // One bit, P3 clock, P2 input, capture only.
        '{3, 3, 32'he0022c, 2, 0}, // RX == 1 branches to HALT.
        '{3, 3, 32'hf00044, 2, 0},
        '{3, 3, 0, 2, 0},
        '{4, 0, 0, 2, 0},
        '{6, 0, 0, 2, 0},
        '{0, 0, 0, 8, 64'h0006020800050000},
        '{13, 4, 32'h07d00040, 2, 0}, // Extend half-period to reach a driven clock during deselection.
        '{2, 1, 3, 2, 0},
        '{3, 3, 32'h200808, 2, 0},
        '{3, 3, 32'he6100b, 2, 0},
        '{3, 3, 0, 2, 0},
        '{4, 0, 0, 2, 0},
        '{6, 0, 0, 2, 0},
        '{13, 4, 32'h000a0040, 2, 64'h0300}, // Config during a running transfer.
        '{12, 0, 0, 4, 64'h00020101} // Reset restored v1.
    };

    task wire_checks;
        spi_frame current_frame;
        ena = 1;
        clocks(6);
        board_reset_n = 1;
        clocks(10);
        for (int i = 0; i < 32; i = i + 1) begin
            current_frame = FRAMES[i];
            frame(current_frame.command, current_frame.length, current_frame.payload,
                  current_frame.reply_length, current_frame.reply);
            if (i == 22 && uio_oe !== 0)
                $fatal(1, "HALT did not release pins");
            if (i == 30) begin
                clocks(550);
                if (uio_oe !== 8'h08 || uio_out !== 8'h08 || !uo_out[1])
                    $fatal(1, "transfer did not stay active");
                ena = 0;
                #1;
                if (uio_oe !== 0 || uo_out !== 0)
                    $fatal(1, "deselection did not release pins");
                ena = 1;
                clocks(6);
                if (uo_out !== 0) $fatal(1, "deselection should require reset");
                board_reset_n = 0;
                clocks(6);
                board_reset_n = 1;
                clocks(10);
            end
        end
    endtask

    integer file, parsed, count;
    reg reset;
    reg [63:0] want_response;
    reg [7:0] want_out, want_oe, want_fault;
    reg want_running, want_parity;
    reg [6:0] want_pc;
    reg [2:0] want_tx_count, want_rx_count;
    initial begin
        file = $fopen("cycles.txt", "r");
        if (file == 0) $fatal(1, "can't open cycles.txt");
        count = 0;
        while (!$feof(file)) begin
            parsed = $fscanf(file, "%h %h %h %h %h %h %h %h %h %h %h %h %h %h\n",
                             reset, pin_in, command, length, payload, want_response, want_out,
                             want_oe, want_running, want_fault, want_pc, want_tx_count,
                             want_rx_count, want_parity);
            if (parsed == -1) break;
            if (parsed != 14) $fatal(1, "invalid stimulus at row %0d", count + 1);
            count = count + 1;
            rst_n = !reset;
            request = command != 0;
            #1;
            if (request && response !== want_response)
                $fatal(1, "row %0d command %h: expected response %h, got %h",
                       count, command, want_response, response);
            #1 clk = 1;
            #1;
            if ({pin_out, pin_oe, running, engine.fault_code, engine.pc, engine.tx_count,
                 engine.rx_count, engine.rx_parity} !==
                {want_out, want_oe, want_running, want_fault, want_pc, want_tx_count,
                 want_rx_count, want_parity})
                $fatal(1, "row %0d expected out=%h oe=%h running=%b fault=%h pc=%0d tx=%0d rx=%0d parity=%b, got %h %h %b %h %0d %0d %0d %b",
                       count, want_out, want_oe, want_running, want_fault, want_pc, want_tx_count,
                       want_rx_count, want_parity, pin_out, pin_oe, running, engine.fault_code,
                       engine.pc, engine.tx_count, engine.rx_count, engine.rx_parity);
            clk = 0;
        end
        $fclose(file);
        request = 0;
        rst_n = 0;
        wire_checks();
        $display("PACKED SERIAL PASS: %0d compared cycles; SPI wire checks passed", count);
        $finish;
    end
endmodule
