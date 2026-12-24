// Packed instruction checks through the top-level SPI and protocol pins.
task packed_caps;
    input [7:0] version;
    begin
        select_host;
        exchange(8'h0c,0); exchange(0,0);
`ifdef QUEUED_GL
        exchange(0,0); exchange(0,2); exchange(0,version); exchange(0,63);
`else
        exchange(0,0); exchange(0,2); exchange(0,version); exchange(0,127);
`endif
        release_host;
    end
endtask

task packed_config;
    input [15:0] half_period, admission_timeout;
    input [7:0] expected;
    begin
        select_host;
        exchange(8'h0d,0); exchange(4,0);
        exchange(half_period[15:8],0); exchange(half_period[7:0],0);
        exchange(admission_timeout[15:8],0); exchange(admission_timeout[7:0],0);
        exchange(0,expected); exchange(0,0);
        release_host;
    end
endtask

task packed_case;
    input [3:0] header;
    input [7:0] reply, fault;
    integer image, words, index, parsed, edges;
    reg [23:0] word;
    reg [7:0] captured;
    reg previous_clock;
    begin
        command(9,0,0,0);
        image = $fopen("sim_build/packed_command.hex","r");
        if (image == 0) fail("packed image missing");
        parsed = $fscanf(image,"%h",words);
        if (parsed != 1 || words < 1 || words > 64) fail("bad packed image length");
        command(2,1,words[23:0],0);
        for (index=0; index<words; index=index+1) begin
            parsed = $fscanf(image,"%h",word);
            if (parsed != 1) fail("bad packed word");
            command(3,3,word,0);
        end
        $fclose(image);
        command(4,0,0,0);
        edges = 0;
        captured = 0;
        previous_clock = 0;
        uio_in[2] = header[3];
        fork
            begin
                command(6,0,0,0);
            end
            begin
                repeat (700) begin
                    @(negedge clk);
                    if (uio_oe[3] && uio_out[3] && !previous_clock) begin
                        if (uio_oe !== 8'h0b || uio_out[0] !== 0)
                            fail("packed serial ownership or select");
                        if (edges >= 4) captured = {captured[6:0],uio_out[1]};
                        edges = edges + 1;
                        if (edges < 4) uio_in[2] = header[3-edges];
                    end
                    previous_clock = uio_oe[3] && uio_out[3];
                end
            end
        join
        if (edges != (fault ? 4 : 12) || captured !== reply || uio_oe !== 0)
            fail("packed reply, edge count or terminal release");
        select_host;
        exchange(0,0); exchange(0,0);
        exchange(0,0); exchange(0,6); exchange(0,2);
        exchange(0,fault != 0 ? 8'h0a : 8'h08); exchange(0,fault);
        exchange(0,fault != 0 ? 8'd7 : words[7:0] - 1'b1);
        exchange(0,0); exchange(0,0);
        release_host;
    end
endtask

// SPI-loaded pin check. The first FOLD consumes a one, the next a zero.
// The final high interval requires BRRX 2 to take the success path.
`ifndef QUEUED_GL
task fold_pin_case;
    integer active;
    begin
        command(2,1,11,0);
        command(3,3,24'hc00080,0); // LOAD_TX 128
        command(3,3,24'h200101,0); // OE P0
        command(3,3,24'h100101,0);
        command(3,3,24'h940007,0);
        command(3,3,24'h100100,0);
        command(3,3,24'h940007,0);
        command(3,3,24'h100101,0);
        command(3,3,24'he0044c,0); // BRRX 2,9
        command(3,3,0,0);
        command(3,3,24'h300004,0);
        command(3,3,0,0);
        command(4,0,0,0);
        active = 0;
        fork
            command(6,0,0,0);
            begin
                repeat (1000) begin
                    @(negedge clk);
                    if (uio_oe !== 0) begin
                        if (uio_oe !== 8'h01 || uio_out !==
                            ((active >= 1 && active <= 9) || active >= 12 ? 8'h01 : 8'h00))
                            fail("FOLD pulse or ownership");
                        active = active + 1;
                    end else if (active > 0 && active < 18)
                        fail("FOLD early release");
                end
            end
        join
        if (active != 18 || uio_oe !== 0 || uo_out[2:1] !== 0)
            fail("FOLD duration, RX result or terminal state");
        $display("FOLD PIN CHECK PASSED");
    end
endtask
`endif

task run_packed_serial;
    begin
        reset_chip;
        packed_caps(1);
        packed_config(2,64,4);
        packed_config(10,64,0);
        packed_caps(2);
`ifndef QUEUED_GL
        fold_pin_case;
`endif
        packed_case(4'ha,8'h96,0);
        packed_case(4'h5,8'h69,0);
        packed_case(4'h0,8'h00,8'h31);
        reset_chip;
        packed_caps(1);
        uio_in = 0;
        $display("PACKED SERIAL PIN CHECKS PASSED");
    end
endtask
