`timescale 1ns/1ps
module autonomous_tb;
    reg clk=0, rst_n=0, request=0;
    reg [7:0] command=0, length=0, pin_in=0;
    reg [31:0] payload=0;
    wire [63:0] response;
    wire [7:0] pin_out, pin_oe;
    wire running, fault, rx_valid, tx_ready;
    protocol_core #(.ENABLE_PACKED_SERIAL(1), .ENABLE_TIMED_RX(1), .ENABLE_AUTONOMOUS_RX(1)) dut(
        .clk(clk), .rst_n(rst_n), .request(request), .command(command), .length(length),
        .payload(payload), .response(response), .pin_in(pin_in), .pin_out(pin_out),
        .pin_oe(pin_oe), .running(running), .fault(fault), .rx_valid(rx_valid), .tx_ready(tx_ready));
    integer fd, parsed, count=0;
    reg reset;
    reg [63:0] want_response;
    reg [7:0] want_out, want_oe, want_fault, want_rx, want_tx, want_flags;
    reg [6:0] want_pc;
    reg want_running;
    initial begin
        fd=$fopen("vectors.txt","r");
        if (!fd) $fatal(1,"vectors missing");
        while (!$feof(fd)) begin
            parsed=$fscanf(fd,"%h %h %h %h %h %h %h %h %h %h %h %h %h %h\n",
                reset,pin_in,command,length,payload,want_response,
                want_out,want_oe,want_running,want_fault,want_pc,want_rx,want_tx,want_flags);
            if (parsed==-1) break;
            if (parsed!=14) $fatal(1,"invalid vector %0d",count);
            rst_n=!reset;
            request=command!=0;
            #1;
            if (request && response!==want_response)
                $fatal(1,"row %0d op %h response %h expected %h",count,command,response,want_response);
            clk=1; #1;
            if ({pin_out,pin_oe,running,dut.fault_code,dut.pc,dut.rx_shift,dut.tx_shift,dut.timed_rx_flags}
                !== {want_out,want_oe,want_running,want_fault,want_pc,want_rx,want_tx,want_flags})
                $fatal(1,"row %0d pc %0d/%0d RX %h/%h TX %h/%h flags %h/%h fault %h/%h",
                    count,dut.pc,want_pc,dut.rx_shift,want_rx,dut.tx_shift,want_tx,
                    dut.timed_rx_flags,want_flags,dut.fault_code,want_fault);
            clk=0; #1; count=count+1;
        end
        $display("PASS autonomous RX RTL %0d compared cycles",count);
        $finish;
    end
endmodule
