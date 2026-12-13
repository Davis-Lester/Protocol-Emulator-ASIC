task timed_rx_reply;
    input [7:0] op, value;
    integer index;
    reg [47:0] expected;
    begin
        select_host;
        expected = {24'd0, 8'd1, value, 8'd0};
        for (index=5; index>=0; index=index-1)
            exchange(index == 5 ? op : 8'd0, expected[index*8 +: 8]);
        release_host;
    end
endtask

task check_uart_tx_byte;
    input [7:0] value;
    integer bit_no;
    begin
        wait (uio_oe[1] && !uio_out[1]);
        #4350;
        if ({uio_oe[1], uio_out[1]} !== 2'b10) fail("timed RX concurrent TX start");
        for (bit_no=0; bit_no<8; bit_no=bit_no+1) begin
            #8700;
            if ({uio_oe[1], uio_out[1]} !== {1'b1, value[bit_no]})
                fail("timed RX concurrent TX data");
        end
        #8700;
        if ({uio_oe[1], uio_out[1]} !== 2'b11) fail("timed RX concurrent TX stop");
    end
endtask

reg timed_rx_exercise = 0;
reg timed_rx_peer_done = 0, timed_rx_tx_done = 0;
initial begin
    wait (timed_rx_exercise);
    wait (uo_out[1]);
    #137;
    uio_in[2] = 0; #1000; uio_in[2] = 1; #9900; // False start.
    uart_frame(8'ha6,1,8510);
    uart_frame(8'h59,1,8860);
    uart_frame(8'h33,1,8700); // Full, overrun.
    uart_frame(8'h81,0,8700); // Bad stop, discarded.
    timed_rx_peer_done = 1;
end

initial begin
    wait (timed_rx_exercise);
    check_uart_tx_byte(8'h96); check_uart_tx_byte(8'h00);
    check_uart_tx_byte(8'hff); check_uart_tx_byte(8'h53);
    timed_rx_tx_done = 1;
end

task run_timed_rx;
    integer word_index;
    begin
        reset_chip;
        uio_in[2] = 1;
        timed_rx_reply(8'h0f,0);
        command(8'h0e,2,24'h00f5,2);
        command(8'h0e,3,24'h0003f5,4);
        command(8'h0f,1,0,2); command(8'h10,1,0,2);
        command(8'h10,0,0,6);
        $readmemh("sim_build/uart_fifo_tx.hex", uart_words);
        command(2,1,13,0);
        for (word_index=0; word_index<13; word_index=word_index+1)
            command(3,3,uart_words[word_index],0);
        command(4,0,0,0);
        command(7,1,24'h96,0); command(7,1,24'h00,0);
        command(7,1,24'hff,0); command(7,1,24'h53,0);
        command(8'h0e,3,24'h00aef5,0);  // P2, 174 clocks, 8 data bits, idle high
        timed_rx_reply(8'h0f,4);
        timed_rx_exercise = 1;
        command(6,0,0,0);
        command(8'h0e,3,24'h00aef4,3); // Reject disable while TX runs.
        #360000;
        if (!timed_rx_peer_done || !timed_rx_tx_done) fail("timed RX exercise timeout");
        if (uo_out[1] !== 1 || uo_out[3] !== 0 || uio_oe !== 8'h02)
            fail("timed RX changed legacy FIFO or pin ownership");
        command(8,0,0,6);
        timed_rx_reply(8'h0f,8'h1e);
        timed_rx_reply(8'h10,8'ha6);
        timed_rx_reply(8'h0f,8'h1d);
        timed_rx_reply(8'h10,8'h59);
        command(8'h10,0,0,6);
        uart_frame(8'hc3,1,8700); // Recover and queue again while running.
        timed_rx_reply(8'h0f,8'h1d);
        command(1,0,0,0);
        timed_rx_reply(8'h0f,0);
        command(8'h10,0,0,6);
        if (uio_oe !== 0) fail("timed RX STOP did not release outputs");

        // Runtime change to an inverted three-bit profile on P5.
        command(8'h0e,3,24'h00202b,0);
        #117; uio_in[5] = 1; #1600; // start
        uio_in[5] = 0; #1600;        // bit 0 = 1
        uio_in[5] = 1; #1600;        // bit 1 = 0
        uio_in[5] = 0; #3200;        // bit 2 = 1 and stop
        timed_rx_reply(8'h0f,5);
        timed_rx_reply(8'h10,8'h05);
        command(9,0,0,0); timed_rx_reply(8'h0f,0);
        command(8'h0e,3,24'h00202b,0);
        command(8'h0e,3,0,0); timed_rx_reply(8'h0f,0);
        command(8'h0e,3,24'h00202b,0);
        reset_chip;
        timed_rx_reply(8'h0f,0);
        command(8'h0e,3,24'h00202b,0);
        #7 ena = 0;
        wait_half;
        reset_chip;
        timed_rx_reply(8'h0f,0);
        $display("TIMED RX PIN CHECKS PASSED");
    end
endtask

reg autonomous_peer_start=0, autonomous_peer_done=0;
reg autonomous_monitor_done=0;
initial begin
    wait (autonomous_peer_start);
    uart_frame(8'ha5,1,8700);
    #15000;
    uart_frame(8'h11,1,8700);
    autonomous_peer_done=1;
end
initial begin
    wait (autonomous_peer_start);
    check_uart_tx_byte(8'ha5);
    check_uart_tx_byte(8'hee);
    autonomous_monitor_done=1;
end
task run_autonomous_rx;
    integer index;
    reg [23:0] words [0:15];
    begin
        reset_chip;
        uio_in[2]=1;
        packed_caps(1);
        packed_config(10,64,0);
        $readmemh("sim_build/autonomous_reply.hex",words);
        command(2,1,16,0);
        for(index=0;index<16;index=index+1) command(3,3,words[index],0);
        command(4,0,0,0);
        command(8'h11,0,0,2);
        command(8'h11,1,2,4);
        command(8'h11,1,1,0);
        command(8'h0e,3,24'h00aef5,0);
        timed_rx_reply(8'h0f,8'h24);
        command(8'h10,0,0,3);
        command(6,0,0,0);
        command(8'h11,1,0,3);
        autonomous_peer_start=1;
        #300000;
        if(!autonomous_peer_done || !autonomous_monitor_done) fail("autonomous reply timeout");
        if(!uo_out[1] || uo_out[2]) fail("autonomous engine state");
        command(1,0,0,0);
        timed_rx_reply(8'h0f,0);
        $display("AUTONOMOUS RX PIN CHECKS PASSED");
    end
endtask
