// Single-drop debug port with one turnaround cycle. Negative edge indices
// cover the optional JTAG reset (-72..-17) and SWJ selection (-16..-1).
integer swd_edges, target_bits, response_bit;
reg [2:0] target_ack;
reg [31:0] target_id;
reg inject_bad_parity, target_in_swd;
reg [15:0] sampled_key;
reg [7:0] sampled_request;
time swd_rise, swd_fall;

always @(negedge clk) begin
    if (swd_checking) begin
        if ((uio_oe & 8'hf3) !== 0) fail("SWD drove unrelated pin");
        if (swd_target_oe && uio_oe[2]) fail("SWDIO bus contention");
    end
end

always @(posedge swd_clock) begin
    if (swd_checking) begin
        if (uio_oe[3] !== 1 || $time-swd_fall < 300) fail("SWCLK low time or direction");
        swd_rise = $time;
        if (swd_edges < 0) begin
            if (uio_oe[2] !== 1 || swd_target_oe !== 0) fail("SWJ selection pin ownership");
            if (swd_edges < -16) begin
                if (swd_line !== 1) fail("SWJ initial high reset clocks");
            end else begin
                sampled_key = {sampled_key[14:0], swd_line};
                // Arm ADIv5 B5.2, in the order sampled on the wire.
                if (swd_edges == -1)
                    target_in_swd = sampled_key === 16'b0111_1001_1110_0111;
            end
        end else if (swd_edges < 66) begin
            if (uio_oe[2] !== 1) fail("host released SWDIO before park");
            if (swd_edges < 58) begin
                if (swd_line !== (swd_edges < 56)) fail("SWD reset and idle clocks");
            end else begin
                sampled_request[swd_edges-58] = swd_line;
                if (swd_edges == 65) begin
                    if (sampled_request[0] !== 1 || sampled_request[4:1] !== 4'b0010 ||
                        sampled_request[5] !== (^sampled_request[4:1]) ||
                        sampled_request[7:6] !== 2'b10) fail("invalid SWD DPIDR request");
                end
            end
        end else if (swd_edges <= 67+target_bits) begin
            if (uio_oe[2] !== 0) fail("host drove target or turnaround slot");
            if (swd_target_oe !== (target_in_swd && swd_edges >= 67 && swd_edges < 67+target_bits))
                fail("SWD target or turnaround drive interval");
        end else if (swd_edges >= 76+target_bits || uio_oe[2] !== 1 || swd_line !== 0)
            fail("SWD recovery idle clocks");
        swd_edges = swd_edges+1;
        // ADIv5 B4.3.1: the target samples and launches on rising edges.
        // The host samples the previous target bit during the preceding low phase.
        response_bit = swd_edges-67;
        swd_target_oe <= #175 (target_in_swd && response_bit >= 0 && response_bit < target_bits);
        if (target_in_swd && response_bit >= 0 && response_bit < target_bits) begin
            if (response_bit < 3) swd_target_bit <= #175 target_ack[response_bit];
            else if (response_bit < 35) swd_target_bit <= #175 target_id[response_bit-3];
            else swd_target_bit <= #175 (^target_id) ^ inject_bad_parity;
        end
    end
end

always @(negedge swd_clock) begin
    if (swd_checking) begin
        if ($time-swd_rise < 400) fail("SWCLK short high pulse");
        swd_fall = $time;
    end
end

task run_swd_dpidr;
    integer fd, log_fd, words, n, scenario, nbits, k;
    reg [23:0] insn;
    reg [7:0] reply;
    reg [7:0] key_tokens [0:15];
    reg [2:0] wire_ack;
    begin
        reset_chip;
        $readmemh("sim_build/swj_key.hex", key_tokens);
        log_fd = $fopen("sim_build/swd_replies.hex","w");
        if (log_fd == 0) fail("SWD replies file");
        for (scenario=0;scenario<8;scenario=scenario+1) begin
            if (scenario == 0 || scenario == 6) begin
                if (scenario == 0) fd = $fopen("sim_build/swd_dpidr.hex","r");
                else fd = $fopen("sim_build/swj_dpidr.hex","r");
                if (fd == 0) fail("SWD image file");
                if ($fscanf(fd,"%h",words) != 1 || words < 1 || words > 64) fail("SWD image length");
                command(2,1,words[23:0],0);
                for (n=0;n<words;n=n+1) begin
                    if ($fscanf(fd,"%h",insn) != 1) fail("short SWD image");
                    command(3,3,insn,0);
                end
                $fclose(fd);
                command(4,0,0,0);
                command(5,1,0,0); // Push-pull, both pins readable.
            end
            case (scenario)
                1: target_ack = 2; // WAIT, no data phase
                2: target_ack = 4; // FAULT, no data phase
                3: target_ack = 7; // corrupt ACK, target still drives a possible data phase
                default: target_ack = 1;
            endcase
            target_id = scenario == 5 ? 32'h6ba01477 : 32'h2ba01477;
            inject_bad_parity = scenario == 4;
            target_bits = (target_ack == 2 || target_ack == 4) ? 3 : 36;
            target_in_swd = scenario < 6;
            sampled_key = 0;
            swd_edges = target_in_swd ? 0 : -72;
            swd_fall = $time;
            swd_checking = 1;
            command(6,0,0,0);
            if (scenario >= 6) begin
                // Corrupt a single bit in transit for the unresponsive JTAG case.
                for (n=0;n<16;n=n+1)
                    command(7,1,key_tokens[n] ^ (scenario == 7 && n == 5),0);
            end
            nbits = 3;
            wire_ack = 0;
            // The SPI host decides how many clocks to issue from the captured
            // ACK. Save each actual read for the Python host decoder.
            for (n=0;n<nbits;n=n+1) begin
                command(7,1,1,0);
                k = 0;
                while (uo_out[3] === 0 && k < 2000) begin
                    @(negedge clk);
                    k = k+1;
                end
                if (uo_out[3] !== 1) fail("timed out waiting for SWD RX_VALID");
                select_host;
                exchange(8,0); exchange(0,0); exchange(0,0); exchange(0,1);
                for (k=7;k>=0;k=k-1) spi_bit(0,reply[k]);
                release_host;
                if (reply[7:1] !== 0) fail("invalid SWD sample");
                $fwrite(log_fd,"%02h ",reply);
                if (n<3) wire_ack[n] = reply[0];
                if (n==2 && wire_ack!=2 && wire_ack!=4) nbits=36;
            end
            $fdisplay(log_fd,"");
            command(7,1,0,0); // Last token returns ownership, clocks idle and halts.
            if (target_in_swd !== (scenario != 7)) fail("SWJ target mode after selection");
            if (wire_ack !== (target_in_swd ? target_ack : 3'b111) || swd_edges != 76+target_bits ||
                uio_oe !== 0 || uo_out[3:1] !== 0) fail("SWD completion, ACK or release");
            swd_checking = 0;
        end
        $fclose(log_fd);
        $display("SWJ SELECTION PIN CHECKS PASSED");
        $display("SWD DPIDR PIN CHECKS PASSED");
    end
endtask
