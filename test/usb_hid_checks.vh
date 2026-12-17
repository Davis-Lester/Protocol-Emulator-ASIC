// Play the checked host traces through the external transceiver logic pins.
task usb_report_command;
    input [7:0] op;
    input [31:0] bytes_lsb_first;
    input [7:0] expected_status;
    integer byte_index;
    begin
        select_host;
        exchange(op, 0);
        exchange(4, 0);
        for (byte_index=0; byte_index<4; byte_index=byte_index+1)
            exchange(bytes_lsb_first[byte_index*8 +: 8], 0);
        exchange(0, expected_status);
        exchange(0, 0);
        release_host;
    end
endtask

task reset_usb;
    begin
        rst_n = 0;
        ui_in = 8'h0c;
        uio_in = 8'h20; // VP=0, VM=1 (low-speed J).
        wait_half;
        if ({uo_out,uio_oe,uio_out} !== 24'b0) fail("USB reset drove pins");
        rst_n = 1;
        wait_half;
        if ({uo_out,uio_oe,uio_out[6],uio_out[2]} !== {8'h20,8'h47,2'b11})
            fail("USB mode or idle transceiver pins");
        ui_in[3] = 0; // Mode stays latched while the SPI host drives its pins.
    end
endtask

task run_usb_hid;
    integer trace, parsed, word_index, tick, resets;
    reg [24:0] word;
    reg [63:0] report, last_report;
    reg [2:0] actual;
    begin
        usb_clock = 1;
        trace = $fopen("sim_build/usb_hid_trace.txt", "r");
        if (!trace) fail("cannot open USB host trace");
        word_index = 0;
        resets = 0;
        last_report = 0;
        parsed = $fscanf(trace, "%h %h", word, report);
        while (parsed == 2) begin
            if (word[24]) begin
                reset_usb;
                resets = resets + 1;
                if (resets == 1) begin
                    usb_report_command(8'h41, 32'hdeadbeef, 3);
                    command(8'h40, 1, 0, 2);
                    command(8'h06, 0, 0, 1);
                end
                last_report = 0;
            end else begin
                if (report != last_report) begin
                    usb_report_command(8'h40, report[31:0], 0);
                    usb_report_command(8'h41, report[63:32], 0);
                    last_report = report;
                end
                uio_in[4] = word[16];
                uio_in[5] = word[17] == word[16];
                for (tick=0; tick<=integer'(word[15:0]); tick=tick+1) begin
                    @(negedge clk);
                    actual = uio_out[2] ? 3'd4 :
                             {1'b0, uio_out[0] == uio_out[1], uio_out[0]};
                    if (uio_oe !== 8'h47 || uio_out[6] !== 1'b1 ||
                        actual !== word[20:18]) begin
                        $display("USB word %0d tick %0d expected %0d got %0d",
                                 word_index, tick, word[20:18], actual);
                        fail("USB transceiver trace");
                    end
                end
            end
            word_index = word_index + 1;
            parsed = $fscanf(trace, "%h %h", word, report);
        end
        `ifdef GL_SHARD
        if (!$feof(trace) || resets != 1)
`else
        if (!$feof(trace) || resets != 5)
`endif
            fail("invalid USB host trace");
        $fclose(trace);

        #3 ena = 0;
        #5;
        if ({uio_oe,uio_out,uo_out} !== 24'b0) fail("USB deselection drove pins");
        ena = 1;
        wait_half;
        if ({uio_oe,uio_out,uo_out} !== 24'b0) fail("USB rearmed without reset");
        usb_clock = 0;
        reset_chip;
        $display("USB HID PIN CHECKS PASSED (%0d scenarios, %0d words)", resets, word_index);
    end
endtask
