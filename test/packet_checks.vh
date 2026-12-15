// Shared official RTL/gate-level packet regression. No hierarchical DUT access.
reg packet_monitor=0, packet_previous=1;
integer packet_cycle=0, packet_due=-1, packet_slot=0, packet_received=0;
reg [7:0] packet_decoded, packet_replies[0:15];
reg packet_level;
always @(negedge clk) begin
    packet_cycle=packet_cycle+1;
    packet_level=uio_oe[1] ? uio_out[1] : 1'b1;
    if(!packet_monitor) begin packet_due=-1;packet_previous=1;end
    else begin
        if(packet_due==-1 && packet_previous && !packet_level)begin
            packet_due=packet_cycle+87;packet_slot=0;packet_decoded=0;
        end
        if(packet_cycle==packet_due)begin
            if(packet_slot==0)begin
                if(packet_level!==0)fail("packet TX start");
            end else if(packet_slot==9)begin
                if(packet_level!==1)fail("packet TX stop");
                if(packet_received>=16)fail("excess packet replies");
                packet_replies[packet_received]=packet_decoded;
                packet_received=packet_received+1;packet_due=-1;
            end else packet_decoded[packet_slot-1]=packet_level;
            if(packet_due!=-1)packet_due=packet_due+174;
            packet_slot=packet_slot+1;
        end
        packet_previous=packet_level;
    end
end

task packet_request;
    input [7:0] value;
    input good_check,good_stop;
    begin
        uart_frame(8'ha5,1,8700);uart_frame(1,1,8700);
        uart_frame(value,1,8700);
        uart_frame(value^8'h01^(good_check?8'h00:8'h01),good_stop,8700);
    end
endtask

task run_packet_reply;
    integer index;
    reg [23:0] image[0:34];
    begin
        reset_chip;uio_in[2]=1;
        packed_caps(1);packed_config(10,64,0);
        command(8'h12,1,1,2);command(8'h12,2,0,4);
        command(8'h12,2,3000,0);
        $readmemh("sim_build/packet_reply.hex",image);
        command(2,1,35,0);
        for(index=0;index<35;index=index+1)command(3,3,image[index],0);
        command(4,0,0,0);command(8'h11,1,1,0);
        command(8'h0e,3,24'h00aef5,0);
        packet_received=0;packet_monitor=1;
        command(6,0,0,0);command(8'h12,2,1,3);
        packet_request(8'h96,1,1);#200000;
        if(packet_received!=2 || packet_replies[0]!==8'h96 || packet_replies[1]!==8'h97)
            fail("packet valid reply");
        packet_request(8'h96,0,1);#200000;
        if(packet_received!=2)fail("bad packet check accepted");
        packet_request(0,1,0);#250000;
        packet_request(0,1,1);#200000;
        if(packet_received!=4 || packet_replies[2]!==0 || packet_replies[3]!==1)
            fail("packet framing recovery");
        uart_frame(8'ha5,1,8700);uart_frame(1,1,8700);#250000;
        packet_request(8'hff,1,1);#200000;
        if(packet_received!=6 || packet_replies[4]!==8'hff || packet_replies[5]!==8'hfe)
            fail("packet timeout recovery");
        if(!uo_out[1] || uo_out[2])fail("packet engine state");
        command(8'h10,0,0,3);timed_rx_reply(8'h0f,8'h24);
        command(1,0,0,0);packet_monitor=0;
        timed_rx_reply(8'h0f,0);
        if(uio_oe!==0)fail("packet STOP output safety");
        $display("PACKET REPLY PIN CHECKS PASSED");
    end
endtask
