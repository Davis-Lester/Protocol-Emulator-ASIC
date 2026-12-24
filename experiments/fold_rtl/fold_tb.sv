`timescale 1ns/1ps
module fold_tb #(parameter ENABLE=1);
 reg clk=0,rst_n=0,request=0;
 reg [7:0] command=0,length=0,pin_in=255;
 reg [31:0] payload=0;
 wire [63:0] response;
 wire [7:0] pin_out,pin_oe;
 wire running,fault,rx_valid,tx_ready;
 protocol_core #(.ENABLE_PACKED_SERIAL(1),.ENABLE_TIMED_RX(1),.ENABLE_AUTONOMOUS_RX(1),
   .ENABLE_PACKET_OPS(1),.ENABLE_BYTE_OPS(1),.ENABLE_AUTONOMOUS_TX(1),
   .ENABLE_QUEUED_TRANSFER(1),.ENABLE_FOLD(ENABLE)) dut(.*);

 task automatic tick;
   #10;
   if(request && response[63:56]!==0)$fatal(1,"command %h rejected %h",command,response);
   clk=1; #10; clk=0; request=0;
 endtask
 task automatic host(input [7:0] cmd, input [7:0] len, input [31:0] data);
   command=cmd; length=len; payload=data; request=1; tick();
 endtask
 task automatic init(input bit v2);
   rst_n=0; tick(); rst_n=1;
   if(v2)host(13,4,32'h00030001);
   host(12,0,0);
   if(response[39:32] !== (ENABLE ? 8'h7f : 8'h3f))$fatal(1,"capabilities %h",response);
 endtask
 task automatic probe(input [23:0] op);
   host(2,1,3); host(3,3,24'hc00080); host(3,3,op); host(3,3,0);
   host(4,0,0); host(6,0,0); tick(); tick();
 endtask
 task automatic illegal_check;
   if(running!==0 || dut.fault_code!==1 || pin_oe!==0)$fatal(1,"illegal control");
 endtask
 integer fd,n,k,j,cycles=0,images=0;
 reg [31:0] a,b,c,d,e,f,g,h,i,z,preload,prelen;
 initial begin
   init(0); probe(24'h940003); illegal_check();
   init(1); probe(24'h930003); illegal_check();
   init(1); probe(24'h940003);
   if(!ENABLE)begin illegal_check(); $display("PASS disabled"); $finish; end
   if(dut.delay_left!==3)$fatal(1,"issue");
   host(1,0,0);
   if({running,fault,pin_oe,dut.delay_left}!==0)$fatal(1,"stop");
   host(6,0,0); tick(); tick();
   if(dut.delay_left!==3)$fatal(1,"restart");
   rst_n=0; #2;
   if({running,fault,pin_oe,dut.delay_left}!==0)$fatal(1,"async reset");
   // Queue owns P3..6, autonomous TX owns P1. Delay bits never select pins.
   for(k=0;k<2;k=k+1)begin
     init(1);
     host(24,4,32'h01233500); host(25,4,32'h03000000); host(26,2,16'h0808);
     host(19,4,32'h01010800); host(20,4,32'h04000000); host(21,2,0);
     probe(k ? 24'h940003 : 24'h940001);
     if(fault!==0 || dut.rx_shift!==1 || dut.delay_left!==(k ? 3 : 1))$fatal(1,"ownership");
     host(1,0,0);
     probe(k ? 24'h900003 : 24'h900001); illegal_check();
   end
   fd=$fopen("fold.vec","r"); if(!fd)$fatal(1,"vectors");
   while(!$feof(fd))begin
     n=$fscanf(fd,"%h %h %h %h %h %h %h %h %h %h\n",a,b,c,d,e,f,g,h,i,z);
     if(n==-1)break;
     if(n!=10)$fatal(1,"format");
     case(a)
       1:begin init(1); host(2,1,b); images=images+1; end
       2:begin
         host(3,3,b);
         if(dut.write_index==dut.word_count)begin
           host(4,0,0);
           if(prelen)host(10,prelen,preload);
           host(6,0,0);
         end
       end
       3:for(j=0;j<b;j=j+1)begin
         if(!j && c[24])host(10,3,c[23:0]); else tick();
         if({dut.pc,dut.tx_shift,dut.rx_shift,dut.delay_left,pin_out,pin_oe,running,fault}
             !== {d[6:0],e[7:0],f[7:0],g[15:0],h[7:0],i[7:0],z[0],1'b0})
           $fatal(1,"cycle %d image %d pc %d/%d tx %h/%h rx %h/%h delay %d/%d pins %h/%h oe %h/%h fault %h",cycles,images,dut.pc,d,dut.tx_shift,e,dut.rx_shift,f,dut.delay_left,g,pin_out,h,pin_oe,i,dut.fault_code);
         g=g-1; cycles=cycles+1;
       end
       default:$fatal(1,"tag");
     endcase
     if(a==1)begin prelen=c; preload=d; end
   end
   $display("PASS enabled %0d images %0d cycles",images,cycles); $finish;
 end
 initial #200000000 $fatal(1,"timeout");
endmodule
