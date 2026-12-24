`timescale 1ns/1ps
`ifdef BYTE_SPI_EMBEDDED
module tx_spi_tb(input wire start, output reg done=0);
`else
module tx_spi_tb;
`endif
    reg clk=0, rst_n=0, ena=0;
    reg [7:0] ui_in=8'h04,uio_in=8'h04;
    wire [7:0] uo_out,uio_out,uio_oe;
`ifdef BYTE_SPI_EMBEDDED
    always #25 clk=~clk;
`else
    always #1 clk=~clk;
`endif
`ifdef GL_TEST
    tt_um_davis_lester_protocol_emulator board(.*);
`else
    tt_um_davis_lester_protocol_emulator #(.ENABLE_PACKET_OPS(1),.ENABLE_BYTE_OPS(1),.ENABLE_AUTONOMOUS_TX(1)) board(.*);
`endif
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
        if(actual!==expected)$fatal(1,"packet SPI op %h expected %h got %h",op,expected,actual);
    endtask
    task automatic uart_byte(input [7:0] value,input bit good_stop=1);
        integer i;
        uio_in[2]=0;clocks(174);
        for(i=0;i<8;i++)begin uio_in[2]=value[i];clocks(174);end
        uio_in[2]=good_stop;clocks(174);uio_in[2]=1;
    endtask
    reg monitor=0;
    reg [7:0] expected_bytes[0:2047];
    integer wanted=0;
    reg [7:0] replies[0:2047];
    integer received=0, monitor_cycle=0, monitor_due=-1, monitor_slot=0;
    reg previous_tx=1, tx_level;
    reg [7:0] decoded;
    always @(negedge clk) begin
        monitor_cycle++;
        tx_level=uio_oe[1] ? uio_out[1] : 1'b1;
        if(!monitor) begin monitor_due=-1; previous_tx=1; end
        else begin
            if(monitor_due==-1 && previous_tx && !tx_level)begin
                monitor_due=monitor_cycle+87;monitor_slot=0;decoded=0;
            end
            if(monitor_cycle==monitor_due)begin
                if(monitor_slot==0)begin
                    if(tx_level!==0)$fatal(1,"bad TX start");
                end else if(monitor_slot==9)begin
                    if(tx_level!==1)$fatal(1,"bad TX stop");
                    if(received>=wanted || decoded!==expected_bytes[received])
                        $fatal(1,"byte reply mismatch index %0d got %h wanted %h",received,decoded,expected_bytes[received]);
                    replies[received]=decoded;received++;monitor_due=-1;
                end else decoded[monitor_slot-1]=tx_level;
                if(monitor_due!=-1)monitor_due+=174;
                monitor_slot++;
            end
            previous_tx=tx_level;
        end
    end

    reg [23:0] image[0:44];
    reg [7:0] request_bytes[0:20];
    function automatic [15:0] crc_byte(input [15:0] initial_crc,input [7:0] value);
        reg [15:0] c;integer k;
        begin
            c=initial_crc^{value,8'h00};
            for(k=0;k<8;k++) c=c[15] ? (c<<1)^16'h1021 : c<<1;
            crc_byte=c;
        end
    endfunction
    task automatic prepare_request(input integer n,input integer corrupt=0);
        reg [15:0] c;integer k;
        begin
            request_bytes[0]=8'ha5;request_bytes[1]=1;request_bytes[2]=n[7:0];c=16'hffff;
            c=crc_byte(c,1);c=crc_byte(c,n[7:0]);
            for(k=0;k<n;k++)begin request_bytes[k+3]=(k*73+n)&255;c=crc_byte(c,request_bytes[k+3]);end
            request_bytes[n+3]=c[15:8]^(corrupt==1 ? 8'h01 : 8'h00);
            request_bytes[n+4]=c[7:0]^(corrupt==2 ? 8'h01 : 8'h00);
        end
    endtask
    task automatic offer(input integer n,input integer corrupt=0,input integer bad_stop=-1,input integer prefix=-1);
        integer k,total;
        begin
            prepare_request(n,corrupt);
            if(corrupt==0 && bad_stop==-1 && prefix==-1)begin
                expected_bytes[wanted]=8'h5a;wanted++;
                for(k=1;k<n+5;k++)begin expected_bytes[wanted]=request_bytes[k];wanted++;end
            end
            total=prefix==-1 ? n+5 : prefix;
            for(k=0;k<total;k++)uart_byte(request_bytes[k],k!=bad_stop);
        end
    endtask
    task automatic drained;
        begin
            clocks(45000);
            if(received!=wanted)$fatal(1,"missing replies %0d/%0d",received,wanted);
            if(!uo_out[1] || uo_out[2])$fatal(1,"core fault or halt");
        end
    endtask
    reg [7:0] byte_in_dummy;
    integer i;
    initial begin
        `ifdef BYTE_SPI_EMBEDDED
        wait(start);
        $readmemh("sim_build/autonomous_crc16.hex",image);
`else
        $readmemh("crc16.hex",image);
`endif
        clocks(3);ena=1;clocks(4);rst_n=1;clocks(8);
`ifdef QUEUED_GL
        host(12,0,0,4,64'h0002013f);
`else
        host(12,0,0,4,64'h0002011f);
`endif
        host(13,4,32'h000a0040,2,0);host(18,2,3000,2,0);
`ifdef QUEUED_GL
        host(12,0,0,4,64'h0002023f);
`else
        host(12,0,0,4,64'h0002021f);
`endif
        host(2,1,45,2,0);
        for(i=0;i<45;i++)host(3,3,{8'd0,image[i]},2,0);
        host(4,0,0,2,0);host(17,1,1,2,0);host(14,3,32'h00aef5,2,0);
        // Invalid staging must not replace a configuration; valid commit is atomic.
        host(8'h13,4,32'h00290800,2,0);host(8'h14,4,32'hae000000,2,0);
        host(8'h15,2,0,2,64'h0400);
        host(8'h13,4,32'h01290800,2,0);host(8'h14,4,32'hae000000,2,0);
        host(8'h15,2,0,2,0);
        host(8'h17,0,0,6,64'h000403002001);
        host(8'h13,4,32'h00290400,2,0);host(8'h14,4,32'h03000000,2,0);
        host(8'h15,2,0,2,64'h0400); // keep the previous good config
        host(8'h17,0,0,6,64'h000403002001);
        host(8'h13,4,32'h012a0800,2,0);host(8'h14,4,32'hae000000,2,0);
        host(8'h15,2,0,2,64'h0400); // receiver owns P2
        host(14,3,32'h00aef3,2,64'h0300); // TX owns P1
        host(5,1,2,2,64'h0300); // TX cannot be open-drain
        ui_in[2]=0;clocks(10);spi_byte(8'h13,byte_in_dummy);spi_byte(4,byte_in_dummy);
        spi_byte(8'hff,byte_in_dummy);ui_in[2]=1;clocks(10); // partial config frame
        host(8'h17,0,0,6,64'h000403002001);
        monitor=1;host(6,0,0,2,0);
        host(7,1,32'h96,2,64'h0300);
        host(8'h13,4,32'h01290800,2,64'h0300);
`ifndef GL_SHARD
        for(i=0;i<=16;i++)begin offer(i);drained();end
`else
        if (`GL_SHARD==30) for(i=0;i<=8;i++)begin offer(i);drained();end
        if (`GL_SHARD==31) for(i=9;i<=16;i++)begin offer(i);drained();end
`endif
`ifdef GL_SHARD
        if (`GL_SHARD==32) begin
`endif
        offer(3,1);clocks(8000);offer(3);drained();
        offer(3,2);clocks(8000);offer(3);drained();
`ifdef GL_SHARD
        end
        if (`GL_SHARD==33) begin
`endif
        for(i=0;i<8;i++)begin offer(3,0,i);clocks(8000);offer(3);drained();end
`ifdef GL_SHARD
        end
        if (`GL_SHARD==34) begin
`endif
        for(i=1;i<8;i++)begin offer(3,0,-1,i);clocks(8000);offer(3);drained();end
`ifdef GL_SHARD
        end
        if (`GL_SHARD==32) begin
`endif
        uart_byte(8'ha5);uart_byte(1);uart_byte(255);clocks(8000);offer(0);drained();
`ifdef GL_SHARD
        end
        if (`GL_SHARD==36) begin
            for(i=0;i<8;i++)offer(16);
            drained();
        end
        if (`GL_SHARD==37) begin
`else
        // Continuous receive while earlier packets are being transmitted.
        for(i=0;i<32;i++)offer(16);
        drained();
`endif
        // Host-owned full FIFO, atomic rejection, STOP release and rearming.
        monitor=0;host(1,0,0,2,0);
        host(8'h13,4,32'h01210800,2,0);host(8'h14,4,32'hffff0000,2,0);
        host(8'h15,2,0,2,0);host(17,1,1,2,0);host(14,3,32'h00aef5,2,0);
        host(6,0,0,2,0);
        for(i=0;i<8;i++)host(8'h0a,4,32'h12345678,2,0);
        host(8'h0a,4,32'habcd1234,2,64'h0500); // only one queue slot free
        host(7,1,32'h96,2,0); // 32 queued plus the active frame
        host(8'h17,0,0,6,64'h00040d202001);
        host(7,1,32'h53,2,64'h0500);
        host(8'h17,0,0,6,64'h00040d202001);
        host(1,0,0,2,0);
        if(uio_oe!=0)$fatal(1,"host FIFO STOP pin release");
        host(8'h17,0,0,6,64'h000401002001);
        host(7,1,32'h53,2,64'h0300);
        host(8'h13,4,32'h01290800,2,0);host(8'h14,4,32'hae000000,2,0);
        host(8'h15,2,0,2,0);host(17,1,1,2,0);host(14,3,32'h00aef5,2,0);
        host(6,0,0,2,0);monitor=1;
`ifdef GL_SHARD
        end
        if (`GL_SHARD==35) begin
`endif
        host(1,0,0,2,0);host(15,0,0,3,64'h000100);
        if(uio_oe!=0)$fatal(1,"STOP pin release");
        host(9,0,0,2,0);host(17,1,1,2,0);host(14,3,32'h00aef5,2,0);host(6,0,0,2,0);
        offer(16);drained();
        // Abort a live serialized reply through the top's asynchronous enable.
        offer(16);clocks(25);monitor=0;ena=0;clocks(4);
        if(uio_oe!=0)$fatal(1,"deselection pin release");
        ena=1;rst_n=0;clocks(4);rst_n=1;clocks(8);
`ifdef QUEUED_GL
        host(12,0,0,4,64'h0002013f);host(6,0,0,2,64'h0300);
`else
        host(12,0,0,4,64'h0002011f);host(6,0,0,2,64'h0300);
`endif
`ifdef GL_SHARD
        end
`endif
`ifdef GL_SHARD
        case (`GL_SHARD)
          30: if(received!=81) $fatal(1,"CRC length-low count");
          31: if(received!=140) $fatal(1,"CRC length-high count");
          32: if(received!=21) $fatal(1,"CRC integrity count");
          33: if(received!=64) $fatal(1,"CRC stop count");
          34: if(received!=56) $fatal(1,"CRC truncation count");
          35: if(received!=21) $fatal(1,"CRC abort count");
          36: if(received!=168) $fatal(1,"CRC stream count");
          37: if(received!=0) $fatal(1,"CRC host pressure count");
          default: $fatal(1,"Invalid autonomous TX shard");
        endcase
`endif
        $display("PASS byte SPI 45-word loading, lengths 0..16, %0d checked reply bytes, CRC/framing/truncation recovery, STOP/reset/deselection",received);
`ifdef BYTE_SPI_EMBEDDED
        done=1;
`else
        $finish;
`endif
    end
`ifdef BYTE_SPI_EMBEDDED
    initial begin wait(start); #220000000; if(!done)$fatal(1,"byte SPI deadline");end
`else
    initial begin #10000000;$fatal(1,"byte SPI deadline");end
`endif
endmodule
