`timescale 1ns/1ps
module packet_spi_tb;
    reg clk=0, rst_n=0, ena=0;
    reg [7:0] ui_in=8'h04,uio_in=8'h04;
    wire [7:0] uo_out,uio_out,uio_oe;
    always #1 clk=~clk;
    tt_um_davis_lester_protocol_emulator #(.ENABLE_PACKET_OPS(1),.ENABLE_BYTE_OPS(0)) board(.*);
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
    task automatic packet(input [7:0] value,input bit good_check=1,input bit good_stop=1);
        uart_byte(8'ha5);uart_byte(1);uart_byte(value);
        uart_byte(value^8'h01^(good_check?8'h00:8'h01),good_stop);
    endtask
    reg monitor=0;
    reg [7:0] replies[0:15];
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
                    replies[received]=decoded;received++;monitor_due=-1;
                end else decoded[monitor_slot-1]=tx_level;
                if(monitor_due!=-1)monitor_due+=174;
                monitor_slot++;
            end
            previous_tx=tx_level;
        end
    end
    reg [23:0] image[0:34];
    integer i;
    initial begin
        $readmemh("packet.hex",image);
        clocks(3);ena=1;clocks(4);rst_n=1;clocks(8);
        host(12,0,0,4,64'h00020107);
        host(18,1,1,2,64'h0200);
        host(18,2,0,2,64'h0400);
        host(13,4,32'h000a0040,2,0);
        host(18,2,3000,2,0);
        host(12,0,0,4,64'h00020207);
        host(2,1,35,2,0);
        for(i=0;i<35;i++)host(3,3,{8'd0,image[i]},2,0);
        host(4,0,0,2,0);
        host(17,1,1,2,0);
        host(14,3,32'h00aef5,2,0);
        monitor=1;
        host(6,0,0,2,0);
        host(18,2,3,2,64'h0300);
        host(16,0,0,2,64'h0300);
        packet(8'h96);clocks(4000);
        if(received!=2 || replies[0]!=8'h96 || replies[1]!=8'h97)$fatal(1,"first packet reply: count %0d bytes %h %h pc %0d fault %h flags %h RX %h TX %h timeout %0d",received,replies[0],replies[1],board.engine.pc,board.engine.fault_code,board.engine.timed_rx_flags,board.engine.rx_shift,board.engine.tx_shift,board.engine.packet_timeout);
        packet(8'h96,0);clocks(4000);
        if(received!=2)$fatal(1,"bad checksum replied");
        packet(0,1,0);clocks(5000);
        packet(0);clocks(4000);
        if(received!=4 || replies[2]!=0 || replies[3]!=1)$fatal(1,"framing recovery reply");
        uart_byte(8'ha5);uart_byte(1);clocks(5000);
        packet(8'hff);clocks(4000);
        if(received!=6 || replies[4]!=8'hff || replies[5]!=8'hfe)$fatal(1,"timeout recovery reply");
        if(uo_out[2] || !uo_out[1])$fatal(1,"autonomous recovery stopped core");
        host(15,0,0,3,64'h000124);
        host(1,0,0,2,0);
        host(15,0,0,3,64'h000100);
        if(uio_oe!=0)$fatal(1,"STOP did not release pins");
        host(18,2,1,2,0);
        if(board.engine.packet_timeout!=1)$fatal(1,"timeout config");
        // Restart the retained image with a different timeout, then deselect
        // while the reply is actually driving P1.
        host(18,2,3001,2,0);
        host(17,1,1,2,0);
        host(14,3,32'h00aef5,2,0);
        host(6,0,0,2,0);
        packet(8'h53);clocks(25);
        if(!uio_oe[1])$fatal(1,"abort test never reached driven reply");
        monitor=0;
        ena=0;clocks(4);
        if(uio_oe!=0)$fatal(1,"deselection did not release pins");
        ena=1;rst_n=0;clocks(4);rst_n=1;clocks(8);
        host(12,0,0,4,64'h00020107);
        if(board.engine.packet_timeout!=3000)$fatal(1,"timeout reset default");
        host(6,0,0,2,64'h0300);
        $display("PASS packet SPI loading, capability, six checked reply bytes, recovery and deselection");
        $finish;
    end
    initial begin #2000000;$fatal(1,"packet SPI test deadline");end
endmodule
