`default_nettype none
// Dedicated snapshot FIFO and integer-period frame serializer.
module autonomous_tx (
 input wire clk,rst_n,enable,abort,
 input wire [3:0] width,
 input wire [1:0] parity,
 input wire two_stop,msb,idle_level,
 input wire [15:0] bit_ticks,gap,
 input wire [2:0] push_count,input wire [31:0] push_bytes,
 output wire [5:0] free_after_advance,output reg [5:0] count,
 output reg busy,output wire drain_ready,output wire level
);
 reg [7:0] fifo[0:31];
 reg [4:0] head,tail;
 reg [7:0] data;
 reg [3:0] slot;
 reg [15:0] left,gap_left;
 wire [3:0] last_slot=width+{3'd0,parity!=0}+(two_stop?4'd2:4'd1);
 wire finish=busy && left==1 && slot==last_slot;
 wire ready=(!busy && gap_left<=1) || (finish && gap==0);
 wire advance_pop=enable && count!=0 && ready;
 wire pop=advance_pop && !abort;
 assign free_after_advance=6'd32-count+{5'd0,advance_pop};
 assign drain_ready=count==0 && (!busy || finish);
 // Bit indices are modulo eight, including width=8's wrapped zero.
 wire [2:0] selected_bit=msb ? width[2:0]-slot[2:0] : slot[2:0]-3'd1;
 reg logical_level;
 reg [7:0] data_mask;
 always @* begin
   data_mask=8'hff >> (4'd8-width);
   if (!busy) logical_level=1;
   else if (slot==0) logical_level=0;
   else if (slot<=width) logical_level=data[selected_bit];
   else if (parity!=0 && slot==width+1) logical_level=(^(data & data_mask)) ^ (parity==2);
   else logical_level=1;
 end
 assign level=(busy ? logical_level : 1'b1) ^ !idle_level;
 // Aborted writes may update dead RAM, but count/head/tail are invalidated
 // on that same edge. A slot is always overwritten before it becomes valid.
 // Qualifying offsets are 0..3; use just two selector bits for the byte mux.
 genvar i;
 generate for(i=0;i<32;i=i+1) begin : write_slot
   localparam [4:0] INDEX=i;
   wire [4:0] offset=INDEX-tail;
   always @(posedge clk)
     if (enable && {1'b0,offset}<{3'd0,push_count})
       fifo[i]<=push_bytes[{~offset[1:0],3'b000} +: 8];
 end endgenerate
 // Abort invalidates the queue/frame immediately. Timing/data registers are
 // dead while busy is clear; scrub them one edge later through a registered
 // cancel, keeping instruction decode/fault logic off their wide D muxes.
 reg cancelled;
 always @(posedge clk or negedge rst_n) begin
   if(!rst_n) cancelled<=1;
   else cancelled<=!enable || abort;
 end
 always @(posedge clk or negedge rst_n) begin
   if(!rst_n) begin head<=0;tail<=0;count<=0;busy<=0;end
   else if(!enable || abort) begin head<=0;tail<=0;count<=0;busy<=0;end
   else begin
     count<=count+{3'd0,push_count}-{5'd0,pop};
     if(push_count!=0) tail<=tail+{2'd0,push_count};
     if(finish) busy<=0;
     if(pop) begin head<=head+1'b1;busy<=1;end
   end
 end
 always @(posedge clk or negedge rst_n) begin
   if(!rst_n) begin data<=0;slot<=0;left<=0;gap_left<=0;end
   else if(!enable || cancelled) begin slot<=0;left<=0;gap_left<=0;end
   else begin
     if(busy) begin
       if(left==1) begin
         if(finish) gap_left<=gap;
         else begin slot<=slot+1'b1;left<=bit_ticks;end
       end else left<=left-1'b1;
     end else if(gap_left!=0) gap_left<=gap_left-1'b1;
     // Read ahead even on abort. busy/count are invalidated on that edge,
     // so this dead snapshot can never become externally visible.
     if(advance_pop) begin data<=fifo[head];slot<=0;left<=bit_ticks;gap_left<=0;end
   end
 end
endmodule
