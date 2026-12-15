`timescale 1ns/1ps
module reset_tb;
reg clk=0, ena=0, rst_n=0;
wire [7:0] default_oe, fpga_oe;
tt_um_davis_lester_protocol_emulator baseline(.clk(clk),.ena(ena),.rst_n(rst_n),.ui_in(8'd4),.uio_in(8'd0),.uo_out(),.uio_out(),.uio_oe(default_oe));
tt_um_davis_lester_protocol_emulator #(.FPGA_SYNC_RESET(1)) board(.clk(clk),.ena(ena),.rst_n(rst_n),.ui_in(8'd4),.uio_in(8'd0),.uo_out(),.uio_out(),.uio_oe(fpga_oe));
task tick; begin #5;clk=1;#5;clk=0;end endtask
task check_active(input bit d,input bit f);
begin if(baseline.active!==d || board.active!==f) $fatal(1,"reset mismatch default=%b fpga=%b expected=%b/%b",baseline.active,board.active,d,f);end endtask
initial begin
    #1; ena=1; tick(); check_active(0,0);
    rst_n=1; tick(); check_active(0,0); tick(); check_active(1,1);
    // A reset pulse between clocks immediately asserts the ASIC reset;
    // the explicitly synchronous FPGA path ignores this unsampled pulse.
    #1;rst_n=0;#1;check_active(0,1);rst_n=1;tick();check_active(0,1);tick();check_active(1,1);
    // A sampled reset asserts both, followed by two-clock release.
    rst_n=0;tick();check_active(0,0);rst_n=1;tick();check_active(0,0);tick();check_active(1,1);
    // Default deselection still asserts reset without a clock.
    ena=0;#1;check_active(0,1);tick();check_active(0,0);
    ena=1;rst_n=1;repeat(3)tick();check_active(0,0);
    rst_n=0;tick();rst_n=1;tick();check_active(0,0);tick();check_active(1,1);
    $display("PASS default asynchronous and FPGA synchronous reset contract");$finish;
end
endmodule
