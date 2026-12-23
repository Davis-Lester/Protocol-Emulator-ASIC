`timescale 1ns/1ps
module replay;
 reg clk=0,rst_n=0,ena=0; reg[7:0]ui_in=4,uio_in=4;wire[7:0]uo_out,uio_out,uio_oe;
 always #10 clk=~clk;
`ifdef QUEUED_GL
 tt_um_davis_lester_protocol_emulator board(.uio_in({uio_in[7:6],uio_out[4],uio_in[4:0]}),.*);
 wire observed_running=board.\candidate.engine.running ; wire [6:0]observed_pc={board.\candidate.engine.pc[6] ,board.\candidate.engine.pc[5] ,board.\candidate.engine.pc[4] ,board.\candidate.engine.pc[3] ,board.\candidate.engine.pc[2] ,board.\candidate.engine.pc[1] ,board.\candidate.engine.pc[0] };wire[7:0]observed_rx={board.\candidate.engine.rx_shift[7] ,board.\candidate.engine.rx_shift[6] ,board.\candidate.engine.rx_shift[5] ,board.\candidate.engine.rx_shift[4] ,board.\candidate.engine.rx_shift[3] ,board.\candidate.engine.rx_shift[2] ,board.\candidate.engine.rx_shift[1] ,board.\candidate.engine.rx_shift[0] };
`else
 tt_um_davis_lester_protocol_emulator #(.ENABLE_QUEUED_TRANSFER(1)) board(.uio_in({uio_in[7:6],uio_out[4],uio_in[4:0]}),.*);
`endif
 integer cycle=0,fd,audit;integer i,k;reg noassist=0,recording=0,locked=0,swapquiet=0;
 reg[23:0]image[0:63];reg[7:0]requests[0:11];
    task automatic clocks(input integer n);
        repeat(n) @(negedge clk);
    endtask
    task automatic spi_byte(input [7:0] outgoing,output reg [7:0] incoming);
        integer i;
        for(i=7;i>=0;i--)begin
            ui_in[1]=outgoing[i];clocks(10);
            ui_in[0]=1;clocks(10);incoming[i]=uo_out[0];ui_in[0]=0;
        end
    endtask
    task automatic host(input [7:0] op,input [7:0] n,input [31:0] data,input integer count,input [63:0] expected);
        reg [7:0] byte_in;
        reg [63:0] actual;
        integer i;
        ui_in[2]=0;clocks(10);
        spi_byte(op,byte_in);spi_byte(n,byte_in);
        for(i=int'(n)-1;i>=0;i--)spi_byte(data[i*8+:8],byte_in);
        actual=0;
        for(i=0;i<count;i++)begin spi_byte(0,byte_in);actual={actual[55:0],byte_in};end
        ui_in[2]=1;clocks(10);
        $fdisplay(audit,"HOST %0d %h %h",cycle,op,actual);
        if(actual!==expected)$fatal(1,"packet SPI op %h expected %h got %h",op,expected,actual);
    endtask


 task automatic workload;
 begin
 $fdisplay(fd,"BAD_START %0d",cycle);
 for(i=0;i<12;i++)begin
 if(i==6)begin $fdisplay(fd,"BAD_END %0d",cycle);clocks(10000);$fdisplay(fd,"VALID_START %0d",cycle);end
 uio_in[2]=0;clocks(435);
 for(k=0;k<8;k++)begin uio_in[2]=requests[i][k];clocks(435);end
 uio_in[2]=1;clocks(435);
 end
 $fdisplay(fd,"VALID_END %0d",cycle);clocks(60000);#2;

 $fdisplay(fd,"END %0d",cycle);
 end endtask
 task automatic drained;
 begin
`ifdef QUEUED_GL
 if(board.\candidate.engine.atx_busy !==0 || {board.\candidate.engine.atx_count[5] ,board.\candidate.engine.atx_count[4] ,board.\candidate.engine.atx_count[3] ,board.\candidate.engine.atx_count[2] ,board.\candidate.engine.atx_count[1] ,board.\candidate.engine.atx_count[0] }!==0 || board.\candidate.engine.q_busy !==0 || {board.\candidate.engine.q_pending[3] ,board.\candidate.engine.q_pending[2] ,board.\candidate.engine.q_pending[1] ,board.\candidate.engine.q_pending[0] }!==0 || {board.\candidate.engine.q_completed[3] ,board.\candidate.engine.q_completed[2] ,board.\candidate.engine.q_completed[1] ,board.\candidate.engine.q_completed[0] }!==0 || {board.\candidate.engine.rx_count[2] ,board.\candidate.engine.rx_count[1] ,board.\candidate.engine.rx_count[0] }!==0 || {board.\candidate.engine.tx_count[2] ,board.\candidate.engine.tx_count[1] ,board.\candidate.engine.tx_count[0] }!==0 || uo_out[2]!==0)$fatal(1,"not drained or fault");
`else
 if(board.engine.atx_drain!==1 || board.engine.atx_busy!==0 || board.engine.atx_count!==0 || board.engine.q_busy!==0 || board.engine.q_pending!==0 || board.engine.q_completed!==0 || board.engine.timed_rx_flags[1:0]!==0 || board.engine.rx_count!==0 || board.engine.tx_count!==0 || uo_out[2]!==0)$fatal(1,"not drained or fault");
`endif
 $fdisplay(audit,"DRAINED %0d",cycle);
 end endtask
 always @(negedge rst_n or negedge ena) if(locked)$fatal(1,"reset/deselect during transition");
`ifdef QUEUED_GL
 reg forward_phase=0;reg[6:0]prev_pc=127;
 always @(posedge observed_running)begin $fdisplay(fd,"START %0d",cycle);$fdisplay(audit,"START %0d",cycle);end
 always @(negedge observed_running)if(locked)$fdisplay(audit,"STOP_ACCEPT %0d",cycle);
`else
`endif
 always @(posedge clk)begin
`ifdef QUEUED_GL
 if(observed_pc==29 && prev_pc!=29)$fdisplay(fd,"VALIDATED %0d",cycle);
 if(forward_phase && observed_pc==44 && prev_pc==43)$fdisplay(fd,"RX %0d %h",cycle,observed_rx);
 prev_pc=observed_pc;
`else
 if(board.engine.execute && board.engine.pc==29)$fdisplay(fd,"VALIDATED %0d",cycle);
 if(board.engine.q_retire && board.engine.q_read)$fdisplay(fd,"RX %0d %h",cycle,board.engine.q_data);
 if(board.engine.accept && board.engine.command==6)begin $fdisplay(fd,"START %0d",cycle);$fdisplay(audit,"START %0d",cycle);end
 if(board.engine.accept && board.engine.command==1)$fdisplay(audit,"STOP_ACCEPT %0d",cycle);
`endif
 end
 always @(negedge clk)begin cycle=cycle+1;#1;
 if(locked && (rst_n!==1 || ena!==1))$fatal(1,"lost select/reset");
 if(noassist && ui_in[2:0]!==3'b100)$fatal(1,"host assistance");
`ifdef QUEUED_GL
 if(swapquiet && (uio_oe!==0 || board.\candidate.engine.running !==0))$fatal(1,"swap output/running leak");
`else
 if(swapquiet && (uio_oe!==0 || board.running!==0))$fatal(1,"swap output/running leak");
`endif
 if(recording)$fdisplay(fd,"P %0d %h %h %h",cycle,uio_out,uio_oe,uo_out);
 if(locked)$fdisplay(audit,"P %0d %h %h %h %h %b %b",cycle,ui_in,uio_out,uio_oe,uo_out,rst_n,ena);
 end
 initial begin
 fd=$fopen("reply_only/trace.txt","w");audit=$fopen("audit.txt","w");
 $readmemh("reply_only/image.hex",image);$readmemh("requests.hex",requests);
 clocks(3);ena=1;clocks(4);rst_n=1;clocks(8);
 host(13,4,32'h050000a0,2,0);host(18,2,7500,2,0);
 host(2,1,45,2,0);for(i=0;i<45;i++)host(3,3,{8'd0,image[i]},2,0);host(4,0,0,2,0);
 host(17,1,1,2,0);host(14,3,32'h01b3f5,2,0);
 host(8'h13,4,32'h01290800,2,0);host(8'h14,4,32'hb3010000,2,0);host(8'h15,2,0,2,0);
 host(8'h18,4,32'h0123350c,2,0);host(8'h19,4,32'h00050000,2,0);host(8'h1a,2,16'h0808,2,0);

 recording=1;host(6,0,0,2,0);$fdisplay(fd,"ACK %0d",cycle);locked=1;noassist=1;
 workload();drained();$fclose(fd);recording=0;noassist=0;$fdisplay(audit,"SWAP_BEGIN %0d",cycle);
 host(1,0,0,2,0);clocks(2);#2;
`ifdef QUEUED_GL
 if(uio_oe!==0 || board.\candidate.engine.running !==0)$fatal(1,"STOP release/disarm");
`else
 if(uio_oe!==0 || board.running!==0 || board.engine.timed_rx_flags[5:2]!==0)$fatal(1,"STOP release/disarm");
`endif
 drained();swapquiet=1;$fdisplay(audit,"STOP_CHECKED %0d",cycle);
 host(2,1,47,2,0);$readmemh("forward/image.hex",image);for(i=0;i<47;i++)host(3,3,{8'd0,image[i]},2,0);host(4,0,0,2,0);
 host(17,1,1,2,0);host(14,3,32'h01b3f5,2,0);
`ifdef QUEUED_GL
 if(board.\candidate.engine.atx_configured !==1 || board.\candidate.engine.q_configured !==1)$fatal(1,"profile restore");
`else
 if(board.engine.timed_rx_flags[5]!==1 || board.engine.timed_rx_flags[2]!==1 || board.engine.atx_configured!==1 || board.engine.q_configured!==1)$fatal(1,"profile restore");
`endif
 $fdisplay(audit,"RESTORED %0d",cycle);swapquiet=0;
`ifdef QUEUED_GL
 forward_phase=1;fd=$fopen("forward/trace.txt","w");recording=1;host(6,0,0,2,0);$fdisplay(fd,"ACK %0d",cycle);noassist=1;$fdisplay(audit,"SWAP_END %0d",cycle);
`else
 fd=$fopen("forward/trace.txt","w");recording=1;host(6,0,0,2,0);$fdisplay(fd,"ACK %0d",cycle);noassist=1;$fdisplay(audit,"SWAP_END %0d",cycle);
`endif
 workload();drained();$fclose(fd);$fdisplay(audit,"END %0d",cycle);$fclose(audit);$display("PASS SAME INSTANCE STOP/RELOAD");$finish;
 end
 initial begin clocks(500000);$fatal(1,"cycle watchdog");end
endmodule
