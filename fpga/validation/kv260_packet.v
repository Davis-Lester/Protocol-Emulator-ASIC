// F5. One DUT and independent replay batches. Host uploads two halves per token.
// [31:16] duration; [14] Tern ownership; [13] reset; [11:4] peer; [3] expected MISO.
module kv260_packet(input wire clk,resetn,input wire [19:0] control,output wire [31:0] observation);
 wire [3:0] op=control[19:16];
 reg [3:0] prior;
 reg [31:0] ticks;
 reg [16:0] loaded;
 reg [15:0] addr, left, upper, samples;
 reg [21:0] elapsed,first_error;
 reg [13:0] used;
 reg live,done,failed,old_sck;
 reg [16:0] previous;
 (* ram_style="block" *) reg [31:0] stream[0:65535];
 (* ram_style="block" *) reg [38:0] events[0:8191];
 reg [31:0] word;
 reg [38:0] entry;
 wire push=resetn && !live && !done && op==1 && prior!=1 && !loaded[16];
 wire [15:0] duration=word[31:16];
 wire advance=live && (left==1 || (left==0 && duration==1));
 wire [15:0] index=addr+{15'd0,advance};
 wire [7:0] status,pins,oe;
 wire [16:0] observed={status[1],oe,pins & oe};
 wire change=observed!=previous;
 always @(posedge clk) begin
   if(push) stream[loaded[15:0]]<={upper,control[15:0]};
   word<=stream[index];
   if(live && change && !used[13]) events[used[12:0]]<={elapsed,observed};
   entry<=events[control[12:0]];
 end
 wire [2:0] stimulus=live && duration!=0 ? word[2:0] : 3'd4;
 wire released=resetn && (done || (live && elapsed>=6 && !word[13]));
 tt_um_davis_lester_protocol_emulator #(.FPGA_SYNC_RESET(1),.ENABLE_QUEUED_TRANSFER(1),
     .ENABLE_FOLD(1),.ENABLE_HOST_STORAGE(1)) engine(
   .clk(clk),.ena(1'b1),.rst_n(released),.ui_in({5'd0,stimulus}),
   .uo_out(status),.uio_in(word[11:4]),.uio_out(pins),.uio_oe(oe));
 wire sample=stimulus[0] && !old_sck;
 wire error=status[2] || (sample && (word[3]!=status[0] || (&samples))) ||
            (word[14] && |(oe & 8'h11)) || (change && used[13]) ||
            ({1'b0,addr}>=loaded) || (&elapsed);
 always @(posedge clk) begin
   prior<=op;
   ticks<=resetn ? ticks+1'b1 : 0;
   if(!resetn || (op==9 && !live)) begin
     live<=0;done<=0;failed<=0;loaded<=0;addr<=0;left<=0;elapsed<=0;upper<=0;
     used<=0;previous<=0;old_sck<=0;samples<=0;first_error<=0;
   end else if(!done) begin
     if(op==8 && !live) upper<=control[15:0];
     if(push) loaded<=loaded+1'b1;
     if(!live && op==2 && loaded!=0) live<=1;
     if(live) begin
       if(change && !used[13]) used<=used+1'b1;
       previous<=observed;
       if(error && !failed) begin failed<=1;first_error<=elapsed;end
       old_sck<=stimulus[0];
       if(sample) samples<=samples+1'b1;
       if(duration==0 || (&elapsed) || {1'b0,addr}>=loaded) begin
         live<=0;done<=1;
       end else begin
         elapsed<=elapsed+1'b1;
         if(left==0) left<=duration-1'b1;
         else left<=left-1'b1;
         addr<=index;
       end
     end
   end
 end
 reg [27:0] view_data;
 always @* case(op)
   2: view_data={done,failed,live,3'b0,elapsed};
   3: view_data={6'b0,entry[38:17]};
   4: view_data={11'b0,entry[16:0]};
   5: view_data={14'b0,used};
   6: view_data={6'b0,first_error};
   7: view_data={11'b0,loaded};
   10:view_data={12'b0,samples};
   default: view_data={ticks[25:6],8'hf5};
 endcase
 assign observation={4'ha,view_data};
endmodule
