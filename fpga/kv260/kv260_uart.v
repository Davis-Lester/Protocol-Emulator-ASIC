// Board-only fixture. Both AXI GPIO channels and this module use the 20 MHz clock.
`default_nettype none
module kv260_uart (
    input wire clk, input wire resetn,
    input wire [8:0] control, output wire [31:0] observation
);
    wire [7:0] status, pins, oe;
    wire rst_n = resetn && control[3];
    wire tx_line = oe[1] ? pins[1] : 1'b1;
    wire rx_line;
    wire swd_mode = control[5];
    wire swclk = oe[3] && pins[3];
    wire peer_drive, peer_bit, peer_error, selected;
    wire [3:0] completed;
    wire swdio = oe[2] ? pins[2] : (peer_drive ? peer_bit : 1'b1);
    kv260_swd_peer peer(clk, rst_n && swd_mode, swclk, oe[2], pins[2],
                        control[8:6], peer_drive, peer_bit, peer_error, completed, selected);
    tt_um_davis_lester_protocol_emulator engine (
        .clk(clk), .ena(1'b1), .rst_n(rst_n),
        .ui_in({5'b0,control[2:0]}), .uo_out(status),
        .uio_in({4'b0,swclk,(swd_mode ? swdio : (control[6] ? tx_line : rx_line)),tx_line,1'b0}),
        .uio_out(pins), .uio_oe(oe)
    );

    // Independent 8N1 receiver, center sampling at 20 MHz / 115200 baud.
    reg [3:0] rx_slot;
    reg [7:0] rx_delay, shift, captured;
    reg valid, framing_error;
    always @(posedge clk) begin
        if (!rst_n) begin
            rx_slot <= 0;
            rx_delay <= 0;
            shift <= 0;
            captured <= 0;
            valid <= 0;
            framing_error <= 0;
        end else if (rx_slot == 0) begin
            if (!tx_line) begin
                rx_slot <= 1;
                rx_delay <= 86;
            end
        end else if (rx_delay != 0) rx_delay <= rx_delay - 1'b1;
        else begin
            rx_delay <= 173;
            rx_slot <= rx_slot + 1'b1;
            case (rx_slot)
                1: if (tx_line) rx_slot <= 0; // False start.
                10: begin
                    rx_slot <= 0;
                    if (tx_line) begin
                        captured <= shift;
                        valid <= 1;
                    end else framing_error <= 1;
                end
                default: shift <= {tx_line,shift[7:1]};
            endcase
        end
    end

    // Replay the captured byte once on a rising control[4], after the engine
    // has switched programs and its UART receiver has seen idle.
    reg replay_prev;
    reg [9:0] frame;
    reg [3:0] remaining;
    reg [7:0] tx_delay;
    assign rx_line = (remaining == 0) ? 1'b1 : frame[0];
    always @(posedge clk) begin
        if (!rst_n) begin
            replay_prev <= 0;
            frame <= 10'h3ff;
            remaining <= 0;
            tx_delay <= 0;
        end else begin
            replay_prev <= control[4];
            if (remaining == 0) begin
                if (control[4] && !replay_prev && valid) begin
                    frame <= {1'b1,captured,1'b0};
                    remaining <= 10;
                    tx_delay <= 173;
                end
            end else if (tx_delay != 0) tx_delay <= tx_delay - 1'b1;
            else begin
                frame <= {1'b1,frame[9:1]};
                remaining <= remaining - 1'b1;
                tx_delay <= 173;
            end
        end
    end

    reg [21:0] ticks;
    always @(posedge clk) begin
        if (!resetn) ticks <= 0;
        else ticks <= ticks + 1'b1;
    end
    assign observation = {4'hb,ticks[21:10],(swd_mode ? {2'b0,selected,peer_error,completed} : captured),(remaining != 0),
                          framing_error,valid,status[4:0]};
endmodule
`default_nettype wire
