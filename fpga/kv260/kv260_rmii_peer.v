// The peer uses byte fixtures and fixed zlib CRC-32 results. It observes only
// the pin stream and compares every clock, including all ten clocks per dibit.
module kv260_rmii_peer (
    input wire clk, resetn,
    input wire start, bad_fcs, wait_for_tx, pause_rx,
    input wire tx_en,
    input wire [1:0] txd,
    output wire rx_dv,
    output wire [1:0] rxd,
    output reg tx_pass, tx_fail, overlapped
);
    reg tx_started, start_d, armed, corrupt, start_on_tx;
    reg [7:0] tx_index;
    reg [6:0] rx_index;
    reg [5:0] tx_tick, rx_tick;
    wire [1:0] tx_symbol = tx_tick < 10 ? 2'd0 : tx_tick < 20 ? 2'd1 :
                           tx_tick < 30 ? 2'd2 : 2'd3;
    wire [1:0] rx_symbol = rx_tick < 10 ? 2'd0 : rx_tick < 20 ? 2'd1 :
                           rx_tick < 30 ? 2'd2 : 2'd3;

    function [7:0] tx_byte(input [7:0] index);
        case (index)
            7: tx_byte = 8'hd5;
            132: tx_byte = 8'h2f;
            133: tx_byte = 8'h86;
            134: tx_byte = 8'h62;
            135: tx_byte = 8'h5c;
            default: tx_byte = index < 7 ? 8'h55 : index + 8'd24;
        endcase
    endfunction

    function [7:0] rx_byte(input [7:0] index);
        case (index)
            7: rx_byte = 8'hd5;
            68: rx_byte = 8'hcb;
            69: rx_byte = 8'h14;
            70: rx_byte = 8'hff;
            71: rx_byte = 8'hcb;
            default: rx_byte = index < 7 ? 8'h55 : (index - 8'd8) ^ 8'h5a;
        endcase
    endfunction

    reg sending;
    assign rx_dv = sending;
    wire [7:0] tx_expected = tx_byte(tx_index);
    wire [7:0] rx_value = rx_byte({1'b0, rx_index}) ^ {7'b0, corrupt && rx_index == 68};
    assign rxd = sending ? rx_value[{rx_symbol, 1'b0} +: 2] : 2'b0;

    always @(posedge clk) begin
        if (!resetn) begin
            tx_started <= 0;
            tx_index <= 0;
            tx_tick <= 0;
            tx_pass <= 0;
            tx_fail <= 0;
            start_d <= 0;
            armed <= 0;
            corrupt <= 0;
            start_on_tx <= 0;
            sending <= 0;
            rx_index <= 0;
            rx_tick <= 0;
            overlapped <= 0;
        end else begin
            if (!tx_pass && !tx_fail && (tx_en || tx_started)) begin
                tx_started <= 1;
                if (tx_index == 136) begin
                    tx_pass <= !tx_en;
                    tx_fail <= tx_en;
                end else if (!tx_en || txd != tx_expected[{tx_symbol, 1'b0} +: 2]) begin
                    tx_fail <= 1;
                end else if (tx_tick == 39) begin
                    tx_index <= tx_index + 1'b1;
                    tx_tick <= 0;
                end else begin
                    tx_tick <= tx_tick + 1'b1;
                end
            end

            start_d <= start;
            if (start && !start_d && !sending && !armed) begin
                armed <= 1;
                corrupt <= bad_fcs;
                start_on_tx <= wait_for_tx;
            end
            if (armed && (!start_on_tx || tx_en)) begin
                armed <= 0;
                sending <= 1;
                rx_index <= 0;
                rx_tick <= 0;
            end else if (sending && !pause_rx) begin
                if (rx_index == 71 && rx_tick == 39) begin
                    sending <= 0;
                    if (tx_en)
                        overlapped <= 1;
                end else if (rx_tick == 39) begin
                    rx_index <= rx_index + 1'b1;
                    rx_tick <= 0;
                end else begin
                    rx_tick <= rx_tick + 1'b1;
                end
            end
        end
    end
endmodule
