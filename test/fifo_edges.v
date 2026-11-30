`timescale 1ns/1ps
`default_nettype none

// Drive the core request on a specific execution edge to exercise arbitration.
module fifo_edges;
    reg clk = 0, rst_n = 0, request = 0;
    reg [7:0] command = 0, length = 0;
    reg [31:0] payload = 0;
    wire [63:0] response;
    wire running, fault, tx_ready, rx_valid;
    wire [7:0] pin_out, pin_oe;
    protocol_core dut(.clk(clk), .rst_n(rst_n), .request(request),
        .pin_in(8'h01), .rx_valid(rx_valid), .command(command), .length(length), .payload(payload), .response(response),
        .running(running), .fault(fault), .tx_ready(tx_ready),
        .pin_out(pin_out), .pin_oe(pin_oe));

    task tick;
        begin #25 clk = 1; #25 clk = 0; end
    endtask

    task send;
        input [7:0] op, size;
        input [31:0] data;
        input [7:0] expected;
        begin
            command = op; length = size; payload = data; request = 1;
            #1;
            if (response[63:56] !== expected)
                $fatal(1, "command %h returned %h, expected %h", op, response[63:56], expected);
            tick;
            request = 0;
        end
    endtask

    task check_state;
        input [7:0] expected_pc, count, code;
        begin
            command = 0; length = 0; #1;
            if ({response[23:16], response[15:8], response[31:24]} !== {expected_pc, count, code})
                $fatal(1, "unexpected STATUS response %h", response);
        end
    endtask

    initial begin
        tick; rst_n = 1;
        send(2,1,3,0); send(3,3,32'h800002,0); // GET_TX 2
        send(3,3,32'h900001,0); send(3,3,0,0); // TXBIT P1 LSB then HALT
        send(4,0,0,0); send(6,0,0,0);
        tick; check_state(0,0,0);            // First empty check.
        send(7,1,1,0); check_state(1,0,0);   // Last chance, empty FIFO bypass.
        tick;
        if (pin_out !== 2) $fatal(1, "empty FIFO bypass lost byte");
        tick; send(6,0,0,0);
        tick; tick; check_state(0,0,4);      // No write on the last allowed edge.
        send(7,1,1,0); check_state(0,1,4);   // Late write stays queued.
        send(9,0,0,0);
        send(7,1,1,0); send(7,1,2,0); send(7,1,3,0); send(7,1,4,0);
        send(6,0,0,0); send(7,1,0,5);        // Full at start of the pop edge.
        check_state(1,3,0); tick;
        if (pin_out !== 2) $fatal(1, "full FIFO collision replaced oldest byte");
        tick; send(6,0,0,0); send(7,1,1,0); // Occupied FIFO admits push and pop.
        check_state(1,3,0); tick;
        if (pin_out !== 0) $fatal(1, "nonempty FIFO bypassed older byte");
        tick; // Retire HALT before loading the RX arbitration program.

        // RXBIT samples a high P0, shifting 80, C0, E0, F0, F8 into the queue.
        send(9,0,0,0);
        send(2,1,3,0); send(3,3,32'ha00000,0); send(3,3,32'hb00001,0);
        send(3,3,32'h500000,0); send(4,0,0,0); send(6,0,0,0);
        tick;
        send(8,0,0,6); // Empty at start of first PUT_RX edge.
        repeat (3) begin tick; tick; tick; end
        tick; tick; // Fetch fifth PUT_RX with a full queue.
        command = 8; length = 0; request = 1; #1;
        if (response !== 64'h0001800000000000) $fatal(1, "lost oldest RX byte");
        tick; request = 0;
        send(1,0,0,0);
        command = 0; #1;
        if (response[7:0] !== 4 || !rx_valid || fault) $fatal(1, "RX FIFO collision");
        repeat (3) send(8,0,0,0);
        command = 8; #1;
        if (response !== 64'h0001f80000000000) $fatal(1, "lost simultaneous RX push");
        send(8,0,0,0); send(8,0,0,6);
        // Empty TX accepts all four bytes on the last GET_TX edge.
        send(1,0,0,0); send(9,0,0,0);
        send(2,1,3,0); send(3,3,32'h800002,0);
        send(3,3,32'h900009,0); send(3,3,0,0);
        send(4,0,0,0); send(6,0,0,0);
        tick; send(10,4,32'h807f5634,0);
        check_state(1,3,0);
        tick;
        if (pin_out !== 2) $fatal(1, "burst bypass used wrong byte");
        tick;
        send(10,2,32'habcd,5);
        send(10,1,32'hff,0);
        send(6,0,0,0); send(10,1,32'hff,5);
        check_state(1,3,0);
        tick;
        if (pin_out !== 0) $fatal(1, "burst lost second byte");
        tick;

        // A four-byte burst read and a concurrent engine push snapshot the
        // old entries, including the slot overwritten by that engine push.
        send(9,0,0,0);
        send(2,1,3,0); send(3,3,32'ha00000,0); send(3,3,32'hb00000,0);
        send(3,3,32'h500000,0); send(4,0,0,0); send(6,0,0,0);
        tick;
        send(11,1,1,6); // Pre-edge RX is empty, despite the engine push.
        repeat (3) begin tick; tick; tick; end
        tick; tick;
        command = 11; length = 1; payload = 4; request = 1; #1;
        if (response !== 64'h000480c0e0f00000) $fatal(1, "burst RX snapshot mismatch");
        tick; request = 0;
        send(1,0,0,0);
        command = 11; length = 1; payload = 1; #1;
        if (response !== 64'h0001f80000000000) $fatal(1, "burst RX lost concurrent push");
        send(11,1,1,0); send(11,1,1,6);
        $display("FIFO EDGE CHECKS PASSED");
        $finish;
    end
endmodule
