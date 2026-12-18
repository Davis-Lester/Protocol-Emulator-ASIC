`timescale 1ns/1ps
module tx_cancel_equivalence;
 reg clk=0,rst_n=0,enable=0,abort=0;
 reg [3:0] width=8;
 reg [1:0] parity=0;
 reg two_stop=0,msb=0,idle_level=1;
 reg [15:0] bit_ticks=4,gap=0;
 reg [2:0] push_count=0;
 reg [31:0] push_bytes=0;
 wire [5:0] free_after_advance,count,old_free,old_count;
 wire busy,drain_ready,level,old_busy,old_drain,old_level;
 autonomous_tx dut(.*);
 baseline_autonomous_tx ref_dut(.clk(clk),.rst_n(rst_n),.enable(enable),.abort(abort),.width(width),.parity(parity),.two_stop(two_stop),.msb(msb),.idle_level(idle_level),.bit_ticks(bit_ticks),.gap(gap),.push_count(push_count),.push_bytes(push_bytes),.free_after_advance(old_free),.count(old_count),.busy(old_busy),.drain_ready(old_drain),.level(old_level));
 reg [31:0] rng=32'h72b4a910;
 integer i;
 task step_random;
 begin rng=rng^(rng<<13);rng=rng^(rng>>17);rng=rng^(rng<<5);end
 endtask
 task check;
 begin
 if({free_after_advance,count,busy,drain_ready,level} !== {old_free,old_count,old_busy,old_drain,old_level})
 $fatal(1,"TX external state mismatch cycle %0d",i);
 if(dut.cancelled && (busy || count!=0))$fatal(1,"cancel validity invariant");
 end endtask
 initial begin
 #1;clk=1;#1;clk=0;
 for(i=0;i<200000;i=i+1)begin
 step_random();rst_n=(rng[7:0]!=0);enable=(rng[5:0]!=0);abort=(rng[4:0]==0);
 if(!busy)begin width=5+{2'd0,rng[1:0]};parity=rng[3:2]==3?0:rng[3:2];two_stop=rng[4];msb=rng[5];idle_level=rng[6];bit_ticks=4+{12'd0,rng[11:8]};gap={12'd0,rng[15:12]};end
 #1;check();step_random();push_count={1'b0,rng[1:0]};if({3'd0,push_count}>free_after_advance)push_count=0;push_bytes=rng;
 #1;clk=1;#1;check();clk=0;
 end
 $display("PASS 200000 primitive cycles, all external outputs and cancelled validity invariant");$finish;
 end
endmodule
