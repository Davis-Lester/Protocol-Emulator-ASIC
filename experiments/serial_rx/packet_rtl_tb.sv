`timescale 1ns/1ps
module packet_rtl_tb;
    reg clk=0, rst_n=0, request=0;
    reg [7:0] command=0, length=0, pin_in=0;
    reg [31:0] payload=0;
    wire [63:0] response, off_response;
    wire [7:0] pin_out, pin_oe;
    wire running, fault, rx_valid, tx_ready;
    protocol_core #(.ENABLE_PACKED_SERIAL(1),.ENABLE_TIMED_RX(1),
        .ENABLE_AUTONOMOUS_RX(1),.ENABLE_PACKET_OPS(1)) dut(.*);
    protocol_core #(.ENABLE_PACKED_SERIAL(1),.ENABLE_TIMED_RX(1),
        .ENABLE_AUTONOMOUS_RX(1),.ENABLE_PACKET_OPS(0)) disabled_core(
        .clk(clk),.rst_n(rst_n),.request(request),.command(command),.length(length),
        .payload(payload),.pin_in(pin_in),.response(off_response),
        .pin_out(),.pin_oe(),.running(),.fault(),.rx_valid(),.tx_ready());
    integer fd, parsed, count=0;
    reg reset;
    reg [63:0] want_response;
    reg [7:0] want_out,want_oe,want_fault,want_rx,want_tx,want_flags;
    reg [6:0] want_pc;
    reg [15:0] want_timeout;
    reg want_running,want_parity;
    reg off_reject;
    reg [23:0] off_word;
    string filename="vectors.txt";
    initial begin
        if ($value$plusargs("VECTORS=%s",filename)) begin end
        fd=$fopen(filename,"r");
        if (fd==0) $fatal(1,"vectors missing");
        while (!$feof(fd)) begin
            parsed=$fscanf(fd,"%h %h %h %h %h %h %h %h %h %h %h %h %h %h %h %h %h\n",
                reset,pin_in,request,command,length,payload,want_response,
                want_out,want_oe,want_running,want_fault,want_pc,want_rx,want_tx,want_flags,want_timeout,want_parity);
            if (parsed==-1) break;
            if (parsed!=17) $fatal(1,"invalid vector %0d",count);
            rst_n=!reset;
            #1;
            if (request && response!==want_response)
                $fatal(1,"response row %0d op %h actual %h expected %h",count,command,response,want_response);
            if (request && command==8'h0c && off_response!=={16'h0002,disabled_core.isa_version,8'h03,32'd0})
                $fatal(1,"disabled capability changed");
            if (request && command==8'h12 && off_response!==64'h0100000000000000)
                $fatal(1,"disabled timeout command accepted");
            off_word=disabled_core.word;
            off_reject=rst_n && disabled_core.running && !(request && command==1) &&
                (((off_word & 24'hff00ff)==24'he0003a) || ((off_word & 24'hffc0ff)==24'he0004a) ||
                 ((off_word & 24'hffc0bf)==24'he0000e) || off_word==24'he0001e);
            clk=1; #1;
            if ({pin_out,pin_oe,running,dut.fault_code,dut.pc,dut.rx_shift,dut.tx_shift,dut.timed_rx_flags,dut.packet_timeout,dut.rx_parity}
                !== {want_out,want_oe,want_running,want_fault,want_pc,want_rx,want_tx,want_flags,want_timeout,want_parity})
                $fatal(1,"packet mismatch row %0d pc %0d/%0d RX %h/%h TX %h/%h flags %h/%h out %h/%h oe %h/%h fault %h/%h",
                    count,dut.pc,want_pc,dut.rx_shift,want_rx,dut.tx_shift,want_tx,
                    dut.timed_rx_flags,want_flags,pin_out,want_out,pin_oe,want_oe,dut.fault_code,want_fault);
            if (off_reject && (disabled_core.running || disabled_core.fault_code!=1))
                $fatal(1,"disabled extension executed a packet instruction");
            clk=0; #1; count++;
        end
        $display("PASS packet RTL %0d compared cycles",count);
        $finish;
    end
endmodule
