`timescale 1ns/1ps
module tx_rtl_tb;
 reg clk=0,rst_n=0,request=0;
 reg [7:0] command=0,length=0,pin_in=4;
 reg [31:0] payload=0;
 wire [63:0] response;
 wire [7:0] pin_out,pin_oe;
 wire running,fault,rx_valid,tx_ready;
 protocol_core #(.ENABLE_PACKED_SERIAL(1),.ENABLE_TIMED_RX(1),.ENABLE_AUTONOMOUS_RX(1),
  .ENABLE_PACKET_OPS(1),.ENABLE_BYTE_OPS(1),.ENABLE_AUTONOMOUS_TX(1)) dut(.*);
 wire [63:0] off_response,baseline_response;
 wire [7:0] off_out,off_oe,baseline_out,baseline_oe;
 wire off_running,baseline_running;
 protocol_core #(.ENABLE_PACKED_SERIAL(1),.ENABLE_TIMED_RX(1),.ENABLE_AUTONOMOUS_RX(1),.ENABLE_PACKET_OPS(1),.ENABLE_BYTE_OPS(1),.ENABLE_AUTONOMOUS_TX(0)) off(
 .clk(clk),.rst_n(rst_n),.request(request),.command(command),.length(length),.payload(payload),.pin_in(pin_in),.response(off_response),.pin_out(off_out),.pin_oe(off_oe),.running(off_running),.fault(),.rx_valid(),.tx_ready());
 baseline_protocol_core #(.ENABLE_PACKED_SERIAL(1),.ENABLE_TIMED_RX(1),.ENABLE_AUTONOMOUS_RX(1),.ENABLE_PACKET_OPS(1),.ENABLE_BYTE_OPS(1)) baseline(
 .clk(clk),.rst_n(rst_n),.request(request),.command(command),.length(length),.payload(payload),.pin_in(pin_in),.response(baseline_response),.pin_out(baseline_out),.pin_oe(baseline_oe),.running(baseline_running),.fault(),.rx_valid(),.tx_ready());
 reg use_off=0;
 wire [78:0] observed=use_off ? {off_out,off_oe,off_running,off.fault_code,off.pc,off.rx_shift,off.tx_shift,off.timed_rx_flags,off.atx_count,off.atx_busy,off.atx_wait} :
 {pin_out,pin_oe,running,dut.fault_code,dut.pc,dut.rx_shift,dut.tx_shift,dut.timed_rx_flags,dut.atx_count,dut.atx_busy,dut.atx_wait};
 integer fd,n,count=0;
 reg reset,wrun,wbusy;
 reg [7:0] wo,we,wfault,wrx,wtx,wflags;
 reg [6:0] wpc;
 reg [5:0] wcount;
 reg [15:0] wwait;
 reg [63:0] wresponse;
 string filename="vectors.txt";
 initial begin
  if($value$plusargs("VECTORS=%s",filename)) begin end
  fd=$fopen(filename,"r");if(!fd)$fatal(1,"vectors missing");
  while(!$feof(fd)) begin
   n=$fscanf(fd,"%h %h %h %h %h %h %h %h %h %h %h %h %h %h %h %h %h %h\n",reset,pin_in,request,command,length,payload,wresponse,wo,we,wrun,wfault,wpc,wrx,wtx,wflags,wcount,wbusy,wwait);
   if(n==-1)break;if(n!=18)$fatal(1,"bad vector");
   rst_n=!reset;if(reset)use_off=0;
   if(request && command==12) use_off=wresponse[39:32]==8'h0f;
   #1;
   if(request && (use_off ? off_response : response)!==wresponse)$fatal(1,"response row %0d cmd %h actual %h want %h",count,command,response,wresponse);
   clk=1;#1;
   if(observed !== {wo,we,wrun,wfault,wpc,wrx,wtx,wflags,wcount,wbusy,wwait})
    $fatal(1,"TX mismatch row %0d pc %0d/%0d out %h/%h oe %h/%h count %0d/%0d busy %b/%b wait %0d/%0d fault %h/%h",count,dut.pc,wpc,pin_out,wo,pin_oe,we,dut.atx_count,wcount,dut.atx_busy,wbusy,dut.atx_wait,wwait,dut.fault_code,wfault);
   if({off_response,off_out,off_oe,off_running,off.fault_code,off.pc,off.rx_shift,off.tx_shift,off.timed_rx_flags,off.loop_count,off.rx_parity,off.rx_count,off.tx_count,off.delay_left} !==
      {baseline_response,baseline_out,baseline_oe,baseline_running,baseline.fault_code,baseline.pc,baseline.rx_shift,baseline.tx_shift,baseline.timed_rx_flags,baseline.loop_count,baseline.rx_parity,baseline.rx_count,baseline.tx_count,baseline.delay_left})
      $fatal(1,"feature-off compatibility row %0d",count);
   clk=0;#1;count++;
  end
  $display("PASS autonomous TX RTL %0d compared cycles",count);$finish;
 end
endmodule
