// F4: upload a clocked peer trace from the ARM before releasing the single DUT.
// Each word holds {duration[10:0], expected MISO, UART RX, CS_N, MOSI, SCK}.
// A zero word terminates. Memory is never written during a replay.
module kv260_packet(input wire clk,resetn,input wire [19:0] control,output wire [31:0] observation);
 wire [3:0] op=control[19:16];
 reg [3:0] prior;
 reg [31:0] ticks;
 reg [15:0] loaded;
 reg [14:0] addr;
 reg [10:0] left;
 reg [21:0] elapsed;
 reg [13:0] samples;
 reg [8:0] used;
 reg live,done,failed,old_sck;
 reg [21:0] first_error;
 reg [16:0] previous;
 (* ram_style="block" *) reg [15:0] stream [0:32767];
 reg [15:0] word;
 reg [38:0] events [0:255];
 wire push=resetn && !live && !done && op==1 && prior!=1 && !loaded[15];
 wire advance=live && left==1;
 wire [14:0] index=addr+{14'd0,advance};
 always @(posedge clk) begin
   if(push) stream[loaded[14:0]]<=control[15:0];
   word<=stream[index];
 end
 wire [7:0] status,pins,oe;
 wire [3:0] stimulus=live && word!=0 ? word[3:0] : 4'hc;
 wire released=resetn && (done || (live && elapsed>=6));
 tt_um_davis_lester_protocol_emulator #(.FPGA_SYNC_RESET(1),.ENABLE_QUEUED_TRANSFER(1),
     .ENABLE_FOLD(1),.ENABLE_HOST_STORAGE(1)) engine(
   .clk(clk),.ena(1'b1),.rst_n(released),.ui_in({5'd0,stimulus[2:0]}),
   .uo_out(status),.uio_in({2'b11,pins[4],2'b11,stimulus[3],2'b11}),.uio_out(pins),.uio_oe(oe));
 wire [16:0] observed={status[1],oe,pins & oe};
 wire sample=stimulus[0] && !old_sck;
 wire change=observed!=previous;
 wire error=status[2] || (sample && word[4]!=status[0]) || (change && used[8]) ||
            ({1'b0,addr}>=loaded) || (&elapsed);
 always @(posedge clk) begin
   prior<=op;
   ticks<=resetn ? ticks+1'b1 : 0;
   if(!resetn) begin
     live<=0;done<=0;failed<=0;loaded<=0;addr<=0;left<=0;elapsed<=0;
     used<=0;previous<=0;old_sck<=0;samples<=0;first_error<=0;
   end else if(!done) begin
     if(push) loaded<=loaded+1'b1;
     if(!live && op==2 && loaded!=0) live<=1;
     if(live) begin
       // Capture the result of the preceding DUT edge, including the final one.
       if(change && !used[8]) begin
         events[used[7:0]]<={elapsed,observed};
         used<=used+1'b1;
       end
       previous<=observed;
       if(error && !failed) begin failed<=1;first_error<=elapsed;end
       old_sck<=stimulus[0];
       if(sample) samples<=samples+1'b1;
       if(word==0 || (&elapsed) || {1'b0,addr}>=loaded) begin
         live<=0;done<=1;
       end else begin
         elapsed<=elapsed+1'b1;
         if(left==0) left<=word[15:5]-1'b1;
         else left<=left-1'b1;
         addr<=index;
       end
     end
   end
 end
 wire [38:0] entry=events[control[7:0]];
 reg [27:0] view_data;
 always @* case(op)
   2: view_data={done,failed,live,3'b0,elapsed};
   3: view_data={6'b0,entry[38:17]};
   4: view_data={11'b0,entry[16:0]};
   5: view_data={5'b0,samples,used};
   6: view_data={6'b0,first_error};
   7: view_data={12'b0,loaded};
   default: view_data={ticks[25:6],8'hf4};
 endcase
 assign observation={4'ha,view_data};
endmodule
