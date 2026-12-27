module kv260_packet(input wire clk,resetn,input wire [19:0] control,output wire [31:0] observation);
 wire [7:0] status,pins,oe;
 tt_um_davis_lester_protocol_emulator #(.FPGA_SYNC_RESET(1),.ENABLE_QUEUED_TRANSFER(1),.ENABLE_FOLD(1),.ENABLE_HOST_STORAGE(1)) engine(
 .clk(clk),.ena(1'b1),.rst_n(resetn && control[3]),.ui_in({5'd0,control[2:0]}),
 .uo_out(status),.uio_in(8'hff),.uio_out(pins),.uio_oe(oe));
 wire linein=oe[0] ? pins[0] : 1'b1;
 reg [31:0] ticks;
 reg [17:0] elapsed;
 reg [17:0] stamp[0:79];
 reg [6:0] count;
 reg prev,bad,driven;
 // Capture begins one tick before the first instruction retires.
 // The 8-byte admission scan must keep all pins released through tick 108.
 always @(posedge clk) begin
   ticks<=resetn ? ticks+1'b1 : 0;
   if (!resetn || !control[3] || !control[4]) begin
     elapsed<=0; count<=0; prev<=1; bad<=0; driven<=0;
   end else begin
     if (|oe) driven<=1;
     if (|oe[7:1]) bad<=1;
     if(status[1] && count<80) begin
     if(!(&elapsed)) elapsed<=elapsed+1'b1;
     if ((&elapsed) || oe[0] != (elapsed>=109)) bad<=1;
     if(prev!=linein) begin
       stamp[count]<=elapsed;
       count<=count+1'b1;
     end
     prev<=linein;
     end
   end
 end
 wire [19:0] page=control[19] ? {2'b0,stamp[control[16:10]]} :
    control[18] ? {12'd0,driven,count} : control[17] ? {2'b0,elapsed} : {ticks[21:10],8'hf3};
 assign observation={4'ha,page,bad,oe[0],linein,status[4:0]};
endmodule
