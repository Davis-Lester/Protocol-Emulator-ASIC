`default_nettype none

// Translates one completely received SPI command into packet-slot operations.
module rmii_packet_spi (
    input wire clk, rst_n, request,
    input wire [7:0] command, length,
    input wire [31:0] payload,
    output wire [63:0] response,
    input wire tx_ready, tx_busy, tx_done,
    output wire tx_write, tx_commit, tx_abort,
    output wire [7:0] tx_data,
    input wire rx_pending,
    input wire [6:0] rx_length,
    input wire [7:0] rx_data,
    input wire [2:0] rx_drop,
    output wire rx_release,
    output reg [6:0] rx_index
);
    localparam [7:0] STATUS = 8'h60, TX_WRITE = 8'h61, TX_COMMIT = 8'h62,
                     TX_ABORT = 8'h63, RX_READ = 8'h64, RX_SEEK = 8'h65, RX_RELEASE = 8'h66;
    localparam [7:0] OK = 0, BAD_COMMAND = 1, BAD_LENGTH = 2, BAD_STATE = 3, FULL = 5;

    reg [31:0] tx_bytes;
    reg [2:0] tx_remaining;
    reg [6:0] tx_staged;
    reg tx_completed;
    reg [2:0] last_rx_drop;

    wire writing = tx_remaining != 0;
    wire can_append = tx_ready && !writing;
    wire [7:0] total = {1'b0, tx_staged} + {5'b0, length[2:0]};
    assign tx_write = writing;
    assign tx_data = tx_bytes[31:24];

    reg [7:0] status, reply_size;
    reg [47:0] reply;
    always @* begin
        status = OK;
        reply_size = 0;
        reply = 0;
        case (command)
            STATUS: begin
                if (length != 0) status = BAD_LENGTH;
                else begin
                    reply_size = 5;
                    reply = {4'b0, rx_pending, tx_completed, tx_busy, can_append,
                             5'b0, last_rx_drop, 1'b0, tx_staged,
                             1'b0, rx_length, 1'b0, rx_index, 8'b0};
                end
            end
            TX_WRITE: begin
                if (length == 0 || length > 4) status = BAD_LENGTH;
                else if (tx_busy || writing) status = BAD_STATE;
                else if (total > 124) status = FULL;
            end
            TX_COMMIT: begin
                if (length != 0) status = BAD_LENGTH;
                else if (tx_busy || writing || tx_staged < 14) status = BAD_STATE;
            end
            TX_ABORT: begin
                if (length != 0) status = BAD_LENGTH;
                else if (tx_busy || writing) status = BAD_STATE;
            end
            RX_READ: begin
                if (length != 0) status = BAD_LENGTH;
                else if (!rx_pending || rx_index >= rx_length) status = BAD_STATE;
                else begin
                    reply_size = 1;
                    reply = {rx_data, 40'b0};
                end
            end
            RX_SEEK: begin
                if (length != 1) status = BAD_LENGTH;
                else if (!rx_pending || payload[7:0] >= {1'b0, rx_length}) status = BAD_STATE;
            end
            RX_RELEASE: begin
                if (length != 0) status = BAD_LENGTH;
                else if (!rx_pending) status = BAD_STATE;
            end
            default: status = BAD_COMMAND;
        endcase
    end

    wire accepted = rst_n && request && status == OK;
    assign response = {status, reply_size, reply};
    assign tx_commit = accepted && command == TX_COMMIT;
    assign tx_abort = accepted && command == TX_ABORT;
    assign rx_release = accepted && command == RX_RELEASE;

    always @(posedge clk) begin
        if (!rst_n) begin
            tx_bytes <= 0;
            tx_remaining <= 0;
            tx_staged <= 0;
            tx_completed <= 0;
            last_rx_drop <= 0;
            rx_index <= 0;
        end else begin
            if (tx_done) tx_completed <= 1;
            if (rx_drop != 0) last_rx_drop <= rx_drop;
            if (writing) begin
                tx_bytes <= {tx_bytes[23:0], 8'b0};
                tx_remaining <= tx_remaining - 1'b1;
            end
            if (accepted) begin
                case (command)
                    TX_WRITE: begin
                        // Requests are right aligned. Transmit their first byte first.
                        case (length[2:0])
                            1: tx_bytes <= {payload[7:0], 24'b0};
                            2: tx_bytes <= {payload[15:0], 16'b0};
                            3: tx_bytes <= {payload[23:0], 8'b0};
                            default: tx_bytes <= payload;
                        endcase
                        tx_remaining <= length[2:0];
                        tx_staged <= total[6:0];
                    end
                    TX_COMMIT: begin
                        tx_staged <= 0;
                        tx_completed <= 0;
                    end
                    TX_ABORT: tx_staged <= 0;
                    RX_READ: rx_index <= rx_index + 1'b1;
                    RX_SEEK: rx_index <= payload[6:0];
                    RX_RELEASE: rx_index <= 0;
                    default: ;
                endcase
            end
        end
    end
endmodule

`default_nettype wire
