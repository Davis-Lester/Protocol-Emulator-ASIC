`timescale 1ns/1ps
module queued_event_tb;
 reg clk=0,rst_n=0,running=0,abort=0,start=0,execute=0,request=0;
 reg [7:0] command=0,length=0;reg [31:0] payload=0;reg [23:0] word=0;reg [1:0] raised=0;
 wire [5:0] events;wire [7:0] status;wire [2:0] last_reason;
 queued_transfer #(.ENABLE(1)) dut(.clk(clk),.rst_n(rst_n),.running(running),.abort(abort),.start(start),.execute(execute),.request(request),.command(command),.length(length),.payload(payload),.word(word),.tx_latch(8'd0),.rx_latch(8'd0),.pins(8'd0),.od_mask(8'd0),.uart_mask(8'd0),.uart_flags(8'd0),.raised(raised),.status(status),.response(),.configured(),.owned_mask(),.drive_mask(),.drive_out(),.bad_word(),.retire(),.read_latch(),.read_data(),.events(events),.pending_count(),.completed_count(),.busy(),.wait_count(),.last_reason(last_reason));
 task step;begin #1;clk=1;#1;clk=0;#1;end endtask
 initial begin
  step();rst_n=1;request=1;command=24;length=4;payload=32'h0123350c;step();
  command=25;payload=32'h0a000000;step();command=26;length=2;payload=32'h0808;step();
  if(!dut.configured) $fatal(1,"config failure");
  request=0;running=1;execute=1;word=24'he7187a;raised=3;step();
  if(dut.sticky!==2'b11 || (events&6'h18)!=6'h18)$fatal(1,"set must beat ACK");
  raised=0;step();if(dut.sticky!=0 || (events&6'h06)!=6'h06)$fatal(1,"ACK/levels");
  word=24'he8017a;step();word=24'he6017a;step();
  if(!dut.sticky[0] || last_reason!=4)$fatal(1,"soft event timeout");
  abort=1;step();if(dut.sticky!=0 || last_reason!=0)$fatal(1,"abort event cleanup");
  $display("PASS queued event set/ACK precedence, level readiness, soft timeout and abort");$finish;
 end
endmodule
