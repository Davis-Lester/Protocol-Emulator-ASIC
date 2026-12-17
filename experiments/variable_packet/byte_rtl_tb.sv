`timescale 1ns/1ps
module byte_rtl_tb;
    reg clk=0, rst_n=0, request=0;
    reg [7:0] command=0, length=0, pin_in=0;
    reg [31:0] payload=0;
    wire [63:0] response, off_response;
    wire [7:0] pin_out, pin_oe;
    wire running, fault, rx_valid, tx_ready;
    protocol_core #(.ENABLE_PACKED_SERIAL(1),.ENABLE_TIMED_RX(1),
        .ENABLE_AUTONOMOUS_RX(1),.ENABLE_PACKET_OPS(1),.ENABLE_BYTE_OPS(1)) dut(.*);
    protocol_core #(.ENABLE_PACKED_SERIAL(1),.ENABLE_TIMED_RX(1),
        .ENABLE_AUTONOMOUS_RX(1),.ENABLE_PACKET_OPS(1),.ENABLE_BYTE_OPS(0)) disabled_core(
        .clk(clk),.rst_n(rst_n),.request(request),.command(command),.length(length),
        .payload(payload),.pin_in(pin_in),.response(off_response),
        .pin_out(),.pin_oe(),.running(),.fault(),.rx_valid(),.tx_ready());
    wire [63:0] baseline_response;
    wire [7:0] baseline_out,baseline_oe;
    wire baseline_running,baseline_fault,baseline_rx,baseline_tx;
    baseline_protocol_core #(.ENABLE_PACKED_SERIAL(1),.ENABLE_TIMED_RX(1),
        .ENABLE_AUTONOMOUS_RX(1),.ENABLE_PACKET_OPS(1)) baseline(
        .clk(clk),.rst_n(rst_n),.request(request),.command(command),.length(length),.payload(payload),.pin_in(pin_in),
        .response(baseline_response),.pin_out(baseline_out),.pin_oe(baseline_oe),
        .running(baseline_running),.fault(baseline_fault),.rx_valid(baseline_rx),.tx_ready(baseline_tx));
    integer fd, parsed, count=0;
    reg reset;
    reg [63:0] want_response;
    reg [7:0] want_out,want_oe,want_fault,want_rx,want_tx,want_flags;
    reg [6:0] want_pc;
    reg [15:0] want_timeout;
    reg want_running,want_parity;
    reg off_reject;
    reg [23:0] off_word;
    reg [4:0] want_length,want_remaining,want_cursor,want_valid;
    reg [15:0] want_crc;
    reg [3:0] want_crc_left;
    reg want_return_valid;
    reg [5:0] want_return;
    reg [127:0] want_storage;
    integer byte_index;
    string filename="vectors.txt";
    initial begin
        if ($value$plusargs("VECTORS=%s",filename)) begin end
        fd=$fopen(filename,"r");
        if (fd==0) $fatal(1,"vectors missing");
        while (!$feof(fd)) begin
            parsed=$fscanf(fd,"%h %h %h %h %h %h %h %h %h %h %h %h %h %h %h %h %h %h %h %h %h %h %h %h %h %h\n",
                reset,pin_in,request,command,length,payload,want_response,
                want_out,want_oe,want_running,want_fault,want_pc,want_rx,want_tx,want_flags,want_timeout,want_parity,
                want_length,want_remaining,want_cursor,want_valid,want_crc,want_crc_left,want_return_valid,want_return,want_storage);
            if (parsed==-1) break;
            if (parsed!=26) $fatal(1,"invalid vector %0d",count);
            rst_n=!reset;
            #1;
            if (request && response!==want_response)
                $fatal(1,"response row %0d op %h actual %h expected %h",count,command,response,want_response);
            if (request && command==8'h0c && off_response!=={16'h0002,disabled_core.isa_version,8'h07,32'd0})
                $fatal(1,"disabled capability changed");
            off_word=disabled_core.word;
            off_reject=rst_n && disabled_core.running && !(request && command==1) &&
                ((off_word & 24'hf000ff)==24'he0005a);
            clk=1; #1;
            if ({pin_out,pin_oe,running,dut.fault_code,dut.pc,dut.rx_shift,dut.tx_shift,dut.timed_rx_flags,dut.packet_timeout,dut.rx_parity}
                !== {want_out,want_oe,want_running,want_fault,want_pc,want_rx,want_tx,want_flags,want_timeout,want_parity})
                $fatal(1,"packet mismatch row %0d pc %0d/%0d RX %h/%h TX %h/%h flags %h/%h out %h/%h oe %h/%h fault %h/%h",
                    count,dut.pc,want_pc,dut.rx_shift,want_rx,dut.tx_shift,want_tx,
                    dut.timed_rx_flags,want_flags,pin_out,want_out,pin_oe,want_oe,dut.fault_code,want_fault);
            if ({dut.byte_length,dut.byte_remaining,dut.byte_cursor,dut.byte_valid,dut.byte_crc,dut.byte_crc_left,dut.byte_return_valid}
                !== {want_length,want_remaining,want_cursor,want_valid,want_crc,want_crc_left,want_return_valid})
                $fatal(1,"byte state mismatch row %0d pc %0d crc %h/%h count %0d/%0d valid %0d/%0d",count,dut.pc,dut.byte_crc,want_crc,dut.byte_remaining,want_remaining,dut.byte_valid,want_valid);
            if (want_return_valid && dut.byte_return!==want_return) $fatal(1,"return mismatch row %0d",count);
            for(byte_index=0;byte_index<16;byte_index++)
                if (byte_index<want_valid && dut.byte_storage[byte_index]!==want_storage[byte_index*8+:8])
                    $fatal(1,"storage mismatch row %0d slot %0d",count,byte_index);
            if (off_reject && (disabled_core.running || disabled_core.fault_code!=1))
                $fatal(1,"disabled extension executed a packet instruction");
            if ({disabled_core.response,disabled_core.pin_out,disabled_core.pin_oe,disabled_core.running,
                 disabled_core.fault_code,disabled_core.pc,disabled_core.rx_shift,disabled_core.tx_shift,
                 disabled_core.timed_rx_flags,disabled_core.loop_count,disabled_core.rx_parity,
                 disabled_core.rx_count,disabled_core.tx_count,disabled_core.delay_left}
                !== {baseline_response,baseline_out,baseline_oe,baseline_running,
                 baseline.fault_code,baseline.pc,baseline.rx_shift,baseline.tx_shift,
                 baseline.timed_rx_flags,baseline.loop_count,baseline.rx_parity,
                 baseline.rx_count,baseline.tx_count,baseline.delay_left})
                $fatal(1,"disabled compatibility mismatch row %0d",count);
            clk=0; #1; count++;
        end
        $display("PASS byte RTL %0d compared cycles",count);
        $finish;
    end
endmodule
