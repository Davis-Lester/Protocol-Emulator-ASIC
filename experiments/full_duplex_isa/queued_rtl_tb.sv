`timescale 1ns/1ps
module queued_rtl_tb;
 reg clk=0,rst_n=0,request=0;reg [7:0] command=0,length=0,pin_in=4;reg [31:0] payload=0;
 wire [63:0] response;wire [7:0] pin_out,pin_oe;wire running,fault,rx_valid,tx_ready;
 protocol_core #(.ENABLE_PACKED_SERIAL(1),.ENABLE_TIMED_RX(1),.ENABLE_AUTONOMOUS_RX(1),.ENABLE_PACKET_OPS(1),.ENABLE_BYTE_OPS(1),.ENABLE_AUTONOMOUS_TX(1),.ENABLE_QUEUED_TRANSFER(1)) dut(.*);
 wire [63:0] off_response,ref_response;
 wire [7:0] off_out,off_oe,ref_out,ref_oe;
 wire off_running,ref_running;
 protocol_core #(.ENABLE_PACKED_SERIAL(1),.ENABLE_TIMED_RX(1),.ENABLE_AUTONOMOUS_RX(1),.ENABLE_PACKET_OPS(1),.ENABLE_BYTE_OPS(1),.ENABLE_AUTONOMOUS_TX(1)) off(
 .clk(clk),.rst_n(rst_n),.request(request),.command(command),.length(length),.payload(payload),.pin_in(pin_in),.response(off_response),.pin_out(off_out),.pin_oe(off_oe),.running(off_running),.fault(),.rx_valid(),.tx_ready());
 baseline_protocol_core #(.ENABLE_PACKED_SERIAL(1),.ENABLE_TIMED_RX(1),.ENABLE_AUTONOMOUS_RX(1),.ENABLE_PACKET_OPS(1),.ENABLE_BYTE_OPS(1),.ENABLE_AUTONOMOUS_TX(1)) reference_core(
 .clk(clk),.rst_n(rst_n),.request(request),.command(command),.length(length),.payload(payload),.pin_in(pin_in),.response(ref_response),.pin_out(ref_out),.pin_oe(ref_oe),.running(ref_running),.fault(),.rx_valid(),.tx_ready());
 integer fd,n,rows=0;string filename="vectors.txt";
 reg reset,wrun,wb,qb;reg [7:0] wo,we,wfault,wrx,wtx,wflags;reg [6:0] wpc;reg [5:0] wc;reg [3:0] qp,qr;reg [15:0] ww,qw;reg [2:0] qwhy;reg [63:0] wr;
 initial begin
  if($value$plusargs("VECTORS=%s",filename))begin end
  fd=$fopen(filename,"r");if(fd==0)$fatal(1,"missing vectors");
  while(!$feof(fd))begin
   n=$fscanf(fd,"%h %h %h %h %h %h %h %h %h %h %h %h %h %h %h %h %h %h %h %h %h %h %h\n",reset,pin_in,request,command,length,payload,wr,wo,we,wrun,wfault,wpc,wrx,wtx,wflags,wc,wb,ww,qp,qr,qb,qw,qwhy);
   if(n==-1)break;if(n!=23)$fatal(1,"vector format");rst_n=!reset;#1;
   if(request && response!==wr)$fatal(1,"response row %0d cmd %h got %h want %h",rows,command,response,wr);
   clk=1;#1;
   if({pin_out,pin_oe,running,dut.fault_code,dut.pc,dut.rx_shift,dut.tx_shift,dut.timed_rx_flags,dut.atx_count,dut.atx_busy,dut.atx_wait,dut.q_pending,dut.q_completed,dut.q_busy,dut.q_wait,dut.q_reason} !== {wo,we,wrun,wfault,wpc,wrx,wtx,wflags,wc,wb,ww,qp,qr,qb,qw,qwhy})
    $fatal(1,"queued mismatch row %0d pc %0d/%0d pins %h/%h oe %h/%h fault %h/%h rx %h/%h tx %h/%h q %0d,%0d,%0d/%0d,%0d,%0d age %0d/%0d flags %h/%h",rows,dut.pc,wpc,pin_out,wo,pin_oe,we,dut.fault_code,wfault,dut.rx_shift,wrx,dut.tx_shift,wtx,dut.q_pending,dut.q_completed,dut.q_busy,qp,qr,qb,dut.q_wait,qw,dut.timed_rx_flags,wflags);
   if(dut.q_completed+{3'd0,dut.q_busy}>8)$fatal(1,"reservation invariant");
   if({off_response,off_out,off_oe,off_running,off.fault_code,off.pc,off.rx_shift,off.tx_shift,off.timed_rx_flags,off.loop_count,off.rx_count,off.tx_count} !==
      {ref_response,ref_out,ref_oe,ref_running,reference_core.fault_code,reference_core.pc,reference_core.rx_shift,reference_core.tx_shift,reference_core.timed_rx_flags,reference_core.loop_count,reference_core.rx_count,reference_core.tx_count})$fatal(1,"queued feature-off compatibility row %0d",rows);
   clk=0;#1;rows++;
  end
  $display("PASS queued RTL %0d compared cycles",rows);$finish;
 end
endmodule
