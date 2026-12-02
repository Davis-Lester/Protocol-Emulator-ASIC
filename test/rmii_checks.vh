// Independent PHY trace using fixed FCS fixtures generated with zlib.crc32.
task rmii_spi;
    input [7:0] op, size;
    input [31:0] data;
    input [7:0] status, reply_size;
    input [39:0] reply;
    integer n;
    begin
        select_host;
        exchange(op, 0);
        exchange(size, 0);
        for (n = integer'(size); n > 0; n = n - 1)
            exchange(8'(data >> (8 * (n - 1))), 0);
        exchange(0, status);
        exchange(0, reply_size);
        for (n = 0; n < integer'(reply_size); n = n + 1)
            exchange(0, 8'(reply >> (8 * (4 - n))));
        release_host;
    end
endtask

task rmii_status;
    input [7:0] flags, drop_code, staged, received, cursor;
    begin
        rmii_spi(8'h60, 0, 0, 0, 5, {flags, drop_code, staged, received, cursor});
    end
endtask

function [7:0] rmii_rx_byte;
    input integer index;
    begin
        rmii_rx_byte = 8'(index) ^ 8'h5a;
    end
endfunction

task rmii_drive_byte;
    input [7:0] data;
    integer dibit;
    begin
        for (dibit = 0; dibit < 4; dibit = dibit + 1) begin
            uio_in[4:3] = data[2 * dibit +: 2];
            repeat (10) @(negedge clk);
        end
    end
endtask

task rmii_drive_frame;
    input bad_fcs;
    integer n;
    begin
        @(negedge clk);
        uio_in[5] = 1;
        for (n = 0; n < 7; n = n + 1) rmii_drive_byte(8'h55);
        rmii_drive_byte(8'hd5);
        for (n = 0; n < 60; n = n + 1) rmii_drive_byte(rmii_rx_byte(n));
        rmii_drive_byte(8'hcb ^ {7'b0, bad_fcs});
        rmii_drive_byte(8'h14);
        rmii_drive_byte(8'hff);
        rmii_drive_byte(8'hcb);
        uio_in[5:3] = 0;
        repeat (8) @(negedge clk);
    end
endtask

task rmii_check_tx_byte;
    input [7:0] data;
    integer dibit, tick;
    begin
        for (dibit = 0; dibit < 4; dibit = dibit + 1) begin
            for (tick = 0; tick < 10; tick = tick + 1) begin
                if (uio_out !== {5'b0, 1'b1, data[2 * dibit +: 2]}) begin
                    $display("RMII byte=%02h dibit=%0d tick=%0d expected=%02h got=%02h",
                             data, dibit, tick, {5'b0, 1'b1, data[2 * dibit +: 2]}, uio_out);
                    fail("RMII transmit dibit or duration");
                end
                @(negedge clk);
            end
        end
    end
endtask

task rmii_check_tx_frame;
    integer n;
    begin
        for (n = 0; n < 3000 && !uio_out[2]; n = n + 1) @(negedge clk);
        if (!uio_out[2]) fail("RMII TX never started");
        for (n = 0; n < 7; n = n + 1) rmii_check_tx_byte(8'h55);
        rmii_check_tx_byte(8'hd5);
        for (n = 0; n < 124; n = n + 1) rmii_check_tx_byte(8'(n) + 8'h20);
        rmii_check_tx_byte(8'h2f);
        rmii_check_tx_byte(8'h86);
        rmii_check_tx_byte(8'h62);
        rmii_check_tx_byte(8'h5c);
        if (uio_out !== 0) fail("RMII TX did not return idle");
    end
endtask

reg rmii_start_peer = 0;
reg rmii_tx_checked = 0, rmii_peer_done = 0;
always @(posedge rmii_start_peer) begin
    rmii_check_tx_frame;
    rmii_tx_checked = 1;
end
always @(posedge rmii_start_peer) begin
    // The 60-byte peer frame fits inside our 124-byte transfer.
    @(posedge uio_out[2]);
    rmii_drive_frame(0);
    if (!uo_out[3] || !uio_out[2]) fail("RMII full duplex RX publication");
    rmii_peer_done = 1;
end

task run_rmii;
    integer n;
    reg [7:0] first;
    begin
        rmii_clock = 1;
        rst_n = 0;
        ui_in = 8'h14;
        uio_in = 0;
        wait_half;
        if ({uo_out, uio_oe, uio_out} !== 0) fail("RMII asserted reset drove pins");
        rst_n = 1;
        wait_half;
        if ({uo_out, uio_oe, uio_out} !== 24'h50_07_00) fail("RMII mode pin mapping");
        ui_in[4] = 0;
        rmii_status(1, 0, 0, 0, 0);
        rmii_spi(8'h06, 0, 0, 1, 0, 0);
        rmii_spi(8'h61, 5, 0, 2, 0, 0);
        rmii_spi(8'h62, 0, 0, 3, 0, 0);
        rmii_spi(8'h61, 3, 32'h00123456, 0, 0, 0);
        rmii_status(1, 0, 3, 0, 0);
        rmii_spi(8'h63, 0, 0, 0, 0, 0);
        rmii_status(1, 0, 0, 0, 0);

        // CS deasserted before the fourth byte must leave staging untouched.
        select_host;
        exchange(8'h61, 0);
        exchange(4, 0);
        exchange(8'hff, 0);
        release_host;
        rmii_status(1, 0, 0, 0, 0);

        rmii_spi(8'h61, 1, 32'h20, 0, 0, 0);
        rmii_spi(8'h61, 2, 32'h2122, 0, 0, 0);
        rmii_spi(8'h61, 3, 32'h232425, 0, 0, 0);
        for (n = 6; n < 122; n = n + 4) begin
            first = 8'(n) + 8'h20;
            rmii_spi(8'h61, 4, {first, first + 8'd1, first + 8'd2, first + 8'd3}, 0, 0, 0);
        end
        rmii_spi(8'h61, 2, 32'h9a9b, 0, 0, 0);
        rmii_status(0, 0, 124, 0, 0);
        rmii_spi(8'h61, 1, 32'hff, 5, 0, 0);
        rmii_start_peer = 1;
        rmii_spi(8'h62, 0, 0, 0, 0, 0);
        rmii_spi(8'h61, 1, 32'hff, 3, 0, 0);
        wait (rmii_tx_checked && rmii_peer_done);
        rmii_status(13, 0, 0, 60, 0);
        rmii_drive_frame(0);
        rmii_status(13, 1, 0, 60, 0);
        for (n = 0; n < 60; n = n + 1)
            rmii_spi(8'h64, 0, 0, 0, 1, {rmii_rx_byte(n), 32'b0});
        rmii_spi(8'h64, 0, 0, 3, 0, 0);
        rmii_spi(8'h65, 1, 32'h80, 3, 0, 0);
        rmii_status(13, 1, 0, 60, 60);
        rmii_spi(8'h65, 1, 32'd59, 0, 0, 0);
        rmii_spi(8'h64, 0, 0, 0, 1, {rmii_rx_byte(59), 32'b0});
        rmii_spi(8'h66, 0, 0, 0, 0, 0);
        rmii_status(5, 1, 0, 0, 0);
        rmii_drive_frame(1);
        rmii_status(5, 7, 0, 0, 0);
        rmii_drive_frame(0);
        rmii_status(13, 7, 0, 60, 0);

        // Exercise all accepted payload sizes and remove selection during TX.
        rmii_spi(8'h61, 1, 32'h01, 0, 0, 0);
        rmii_spi(8'h61, 2, 32'h0203, 0, 0, 0);
        rmii_spi(8'h61, 3, 32'h040506, 0, 0, 0);
        rmii_spi(8'h61, 4, 32'h0708090a, 0, 0, 0);
        rmii_spi(8'h61, 4, 32'h0b0c0d0e, 0, 0, 0);
        rmii_spi(8'h62, 0, 0, 0, 0, 0);
        if (!uio_out[2]) fail("RMII short frame did not start");
        #3 ena = 0;
        #5;
        if ({uo_out, uio_oe, uio_out} !== 0) fail("RMII deselection drove pins");
        ena = 1;
        wait_half;
        if ({uo_out, uio_oe, uio_out} !== 0) fail("RMII rearmed without reset");

        // USB takes priority if both straps are high. Then restore engine mode.
        rmii_clock = 0;
        usb_clock = 1;
        rst_n = 0;
        ui_in = 8'h1c;
        uio_in = 8'h20;
        wait_half;
        rst_n = 1;
        wait_half;
        if ({uo_out, uio_oe} !== 16'h20_47) fail("USB priority over RMII strap");
        usb_clock = 0;
        reset_chip;
        $display("ETHERNET RMII PIN CHECKS PASSED");
    end
endtask
