`default_nettype none

// 10 Mb/s, full duplex, with synchronous PHY RX_DV.
module rmii_mac (
    input  wire       clk,
    input  wire       rst_n,
    input  wire       rx_dv,
    input  wire [1:0] rxd,
    input  wire       rx_er,
    output reg        tx_en,
    output reg  [1:0] txd,

    input  wire       tx_write,
    input  wire [7:0] tx_data,
    input  wire       tx_commit,
    input  wire       tx_abort,
    output wire       tx_ready,
    output reg        tx_busy,
    output reg        tx_done,
    output reg        tx_commit_error,

    input  wire       rx_release,
    input  wire [6:0] rx_index,
    output reg  [7:0] rx_data,
    output reg        rx_pending,
    output reg  [6:0] rx_length,
    output reg  [2:0] rx_drop
);
    localparam [31:0] CRC_SEED = 32'hffffffff, CRC_RESIDUE = 32'hdebb20e3;
    // Ethernet sends the lower bit of an RMII dibit first.
    function [31:0] crc_dibit;
        input [31:0] crc;
        input [1:0] data;
        reg [31:0] rotated;
        begin
            rotated = (crc >> 1) ^ ((crc[0] ^ data[0]) ? 32'hedb88320 : 32'd0);
            crc_dibit = (rotated >> 1) ^ ((rotated[0] ^ data[1]) ? 32'hedb88320 : 32'd0);
        end
    endfunction

    localparam [1:0] TX_PREAMBLE = 0, TX_BODY = 1, TX_FCS = 2;
    reg [7:0] tx_memory [0:123];
    reg [6:0] tx_count, tx_index;
    reg [1:0] tx_state, tx_symbol;
    reg [3:0] tx_phase;
    reg [8:0] tx_gap;
    reg [7:0] tx_byte, tx_read;
    reg [31:0] tx_crc;
    wire [6:0] tx_next_index = tx_index + 7'd1;
    wire [6:0] tx_read_index = tx_state == TX_BODY && tx_next_index < tx_count ?
                               tx_next_index : 7'd0;
    wire [6:0] tx_body_length = tx_count < 60 ? 7'd60 : tx_count;
    wire [1:0] tx_symbol_data = tx_state == TX_BODY ? tx_byte[1:0] :
                               tx_state == TX_FCS ? tx_crc[1:0] :
                               (tx_index == 7 && tx_symbol == 3 ? 2'b11 : 2'b01);
    wire [31:0] tx_crc_next = crc_dibit(tx_crc, tx_symbol_data);
    assign tx_ready = !tx_busy && tx_count < 124;

    always @(posedge clk) begin
        if (rst_n && tx_write && tx_ready && !tx_abort && !tx_commit)
            tx_memory[tx_count] <= tx_data;
        // Prefetch the next byte while the current byte takes 40 clocks.
        tx_read <= tx_memory[tx_read_index];
    end

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            tx_count <= 0;
            tx_index <= 0;
            tx_state <= TX_PREAMBLE;
            tx_symbol <= 0;
            tx_phase <= 0;
            tx_gap <= 0;
            tx_byte <= 0;
            tx_crc <= CRC_SEED;
            tx_en <= 0;
            txd <= 0;
            tx_busy <= 0;
            tx_done <= 0;
            tx_commit_error <= 0;
        end else begin
            tx_en <= 0;
            txd <= 0;
            tx_done <= 0;
            tx_commit_error <= 0;
            if (tx_abort) begin
                if (!tx_busy)
                    tx_count <= 0;
            end else if (tx_commit) begin
                if (tx_busy || tx_count < 14)
                    tx_commit_error <= 1;
                else
                    tx_busy <= 1;
            end else if (tx_write && tx_ready) begin
                tx_count <= tx_count + 1'b1;
            end

            if (tx_gap != 0)
                tx_gap <= tx_gap - 1'b1;
            else if (tx_busy) begin
                tx_en <= 1;
                txd <= tx_symbol_data;
                if (tx_phase != 9) begin
                    tx_phase <= tx_phase + 1'b1;
                end else begin
                    tx_phase <= 0;
                    tx_symbol <= tx_symbol + 1'b1;
                    if (tx_state == TX_BODY) begin
                        tx_byte <= tx_byte >> 2;
                        tx_crc <= tx_crc_next;
                    end else if (tx_state == TX_FCS) begin
                        tx_crc <= tx_crc >> 2;
                    end

                    if (tx_symbol == 3) begin
                        tx_index <= tx_next_index;
                        case (tx_state)
                            TX_PREAMBLE: if (tx_index == 7) begin
                                tx_state <= TX_BODY;
                                tx_index <= 0;
                                tx_byte <= tx_read;
                            end
                            TX_BODY: if (tx_next_index == tx_body_length) begin
                                tx_state <= TX_FCS;
                                tx_index <= 0;
                                tx_crc <= ~tx_crc_next;
                            end else begin
                                tx_byte <= tx_next_index < tx_count ? tx_read : 8'd0;
                            end
                            TX_FCS: if (tx_index == 3) begin
                                tx_busy <= 0;
                                tx_count <= 0;
                                tx_done <= 1;
                                tx_gap <= 9'd480;
                                tx_state <= TX_PREAMBLE;
                                tx_index <= 0;
                                tx_crc <= CRC_SEED;
                            end
                            default: tx_state <= TX_PREAMBLE;
                        endcase
                    end
                end
            end
        end
    end

    localparam [2:0] RX_OK = 0, RX_NO_BUFFER = 1, RX_PHY_ERROR = 2, RX_PREAMBLE = 3,
                     RX_ALIGNMENT = 4, RX_RUNT = 5, RX_OVERSIZE = 6, RX_FCS = 7;
    reg [7:0] rx_memory [0:127];
    reg       rx_active, rx_in_body;
    reg [3:0] rx_phase;
    reg [4:0] rx_preamble;
    reg [2:0] rx_error;
    reg [1:0] rx_symbol;
    reg [7:0] rx_count;
    reg [5:0] rx_partial;
    reg [31:0] rx_crc;
    wire rx_sample = rx_active && rx_phase == 5 && rx_error == RX_OK && !rx_er;
    wire [7:0] rx_next_byte = {rxd, rx_partial};
    wire [31:0] rx_crc_next = crc_dibit(rx_crc, rxd);
    reg [2:0] rx_finish;
    always @* begin
        if (rx_error != RX_OK) rx_finish = rx_error;
        else if (!rx_in_body) rx_finish = RX_PREAMBLE;
        else if (rx_phase != 0 || rx_symbol != 0) rx_finish = RX_ALIGNMENT;
        else if (rx_count < 64) rx_finish = RX_RUNT;
        else if (rx_crc != CRC_RESIDUE) rx_finish = RX_FCS;
        else rx_finish = RX_OK;
    end

    always @(posedge clk) begin
        if (rst_n && rx_dv && rx_sample && rx_in_body && rx_symbol == 3 && rx_count < 128)
            rx_memory[rx_count[6:0]] <= rx_next_byte;
        rx_data <= rst_n && rx_pending && rx_index < rx_length ? rx_memory[rx_index] : 8'd0;
    end

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            rx_active <= 0;
            rx_pending <= 0;
            rx_length <= 0;
            rx_phase <= 0;
            rx_preamble <= 0;
            rx_in_body <= 0;
            rx_symbol <= 0;
            rx_count <= 0;
            rx_partial <= 0;
            rx_crc <= CRC_SEED;
            rx_error <= RX_OK;
            rx_drop <= RX_OK;
        end else begin
            rx_drop <= RX_OK;
            if (rx_release) begin
                rx_pending <= 0;
                rx_length <= 0;
            end
            if (rx_dv && !rx_active) begin
                // The first asserted clock is phase zero. Reserve the slot here.
                rx_active <= 1;
                rx_phase <= 1;
                rx_preamble <= 0;
                rx_in_body <= 0;
                rx_symbol <= 0;
                rx_count <= 0;
                rx_crc <= CRC_SEED;
                rx_error <= rx_pending && !rx_release ? RX_NO_BUFFER :
                            (rx_er ? RX_PHY_ERROR : RX_OK);
            end else if (rx_dv) begin
                rx_phase <= rx_phase == 9 ? 4'd0 : rx_phase + 1'b1;
                if (rx_error == RX_OK && rx_er)
                    rx_error <= RX_PHY_ERROR;
                else if (rx_sample) begin
                    if (!rx_in_body) begin
                        if (rxd == 1 && rx_preamble != 31)
                            rx_preamble <= rx_preamble + 1'b1;
                        else if (rxd == 3 && rx_preamble >= 7)
                            rx_in_body <= 1;
                        else
                            rx_error <= RX_PREAMBLE;
                    end else begin
                        rx_partial <= rx_next_byte[7:2];
                        rx_symbol <= rx_symbol + 1'b1;
                        rx_crc <= rx_crc_next;
                        if (rx_symbol == 3) begin
                            if (rx_count == 128)
                                rx_error <= RX_OVERSIZE;
                            else
                                rx_count <= rx_count + 1'b1;
                        end
                    end
                end
            end else if (rx_active) begin
                rx_active <= 0;
                if (rx_finish == RX_OK) begin
                    rx_pending <= 1;
                    // The wrapped 7-bit subtraction maps 128 bytes to 124.
                    rx_length <= rx_count[6:0] - 7'd4;
                end else begin
                    rx_drop <= rx_finish;
                end
            end
        end
    end
endmodule

`default_nettype wire
