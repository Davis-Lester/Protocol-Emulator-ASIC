`timescale 1ns/1ps
`ifdef BYTE_SPI_EMBEDDED
module queued_spi_tb(input wire start, output reg done=0);
`else
module queued_spi_tb;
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
    tt_um_davis_lester_protocol_emulator board(.uio_in({uio_in[7:6],uio_out[4],uio_in[4:0]}),.*);
`else
    tt_um_davis_lester_protocol_emulator #(.ENABLE_PACKET_OPS(1),.ENABLE_BYTE_OPS(1),.ENABLE_AUTONOMOUS_TX(1),.ENABLE_QUEUED_TRANSFER(1)) board(.uio_in({uio_in[7:6],uio_out[4],uio_in[4:0]}),.*);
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

    reg [23:0] image[0:52];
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
    integer i,spi_count=0,spi_bits=0;
    reg spi_last_clock=0,spi_last_cs=1;
    reg [7:0] spi_acc=0;
    wire spi_cs=uio_oe[6] ? uio_out[6]:1'b1;
    always @(negedge clk)begin
      if(spi_last_cs && !spi_cs)begin spi_bits=0;spi_acc=0;end
      if(!spi_cs && uio_out[3] && !spi_last_clock)begin spi_acc={spi_acc[6:0],uio_out[4]};spi_bits++;end
      if(!spi_last_cs && spi_cs && ena)begin
        if(spi_bits!=8 || spi_acc!==8'(spi_count%8))$fatal(1,"SPI peer byte %0d bits %0d data %h",spi_count,spi_bits,spi_acc);
        spi_count++;
      end
      spi_last_clock=uio_out[3];spi_last_cs=spi_cs;
    end
    initial begin
      $readmemh("crc53.hex",image);
      clocks(3);ena=1;clocks(4);rst_n=1;clocks(8);
      host(12,0,0,4,64'h0002013f);host(13,4,32'h000a0040,2,0);host(18,2,3000,2,0);
      host(2,1,53,2,0);for(i=0;i<53;i++)host(3,3,{8'd0,image[i]},2,0);host(4,0,0,2,0);
      host(17,1,1,2,0);host(14,3,32'h00aef5,2,0);
      host(8'h13,4,32'h01290800,2,0);host(8'h14,4,32'hae000000,2,0);host(8'h15,2,0,2,0);
      host(8'h18,4,32'h0123350c,2,0);host(8'h19,4,32'h0a000000,2,0);host(8'h1a,2,16'h0808,2,0);
      monitor=1;host(6,0,0,2,0);
      offer(0);offer(16);offer(8);offer(0);offer(16);offer(8);drained();
      if(received!=78 || spi_count!=8)$fatal(1,"53-word peer counts %0d %0d",received,spi_count);
      host(8'h1c,0,0,6,64'h000403000800);
      host(8'h1d,1,1,2,64'h0300);host(8'h1e,1,1,2,64'h0300);
      host(8'h18,4,32'h0123350c,2,64'h0300);
      monitor=0;host(1,0,0,2,0);if(uio_oe!=0)$fatal(1,"STOP release");
      host(8'h1c,0,0,6,64'h000403000000);
      host(8'h18,4,32'h0023350c,2,0);host(8'h19,4,32'h0a000000,2,0);host(8'h1a,2,16'h0808,2,64'h0400);
      host(8'h1c,0,0,6,64'h000403000000);
      host(17,1,1,2,0);host(14,3,32'h00aef5,2,0);host(6,0,0,2,0);
      // Deselection cancels the restarted program during active work.
      ena=0;#0.1;if(uio_oe!=0)$fatal(1,"asynchronous deselection release");clocks(4);
      ena=1;rst_n=0;clocks(4);rst_n=1;clocks(8);host(6,0,0,2,64'h0300);
      host(8'h1c,0,0,6,64'h000400000000);
      $display("PASS queued 53-word host SPI loading, 78 UART bytes, eight SPI peer bytes, ownership, invalid config, STOP/reset/deselection");$finish;
    end
    initial begin #2000000;$fatal(1,"queued SPI deadline");end
endmodule
