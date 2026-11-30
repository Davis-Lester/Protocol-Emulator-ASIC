module usb_ls_device (
    input  wire        clk,
    input  wire        rst_n,
    input  wire [1:0]  line_in,
    input  wire [6:0]  address,
    output wire        drive,
    output wire [1:0]  line_out,
    output wire        bus_reset,
    output reg         setup_valid,
    input  wire        setup_take,
    output reg  [63:0] setup_payload,
    output reg         out_valid,
    input  wire        out_take,
    output reg  [3:0]  out_length,
    output reg  [63:0] out_payload,
    input  wire        in_commit,
    output wire        in_ready,
    input  wire        in_endpoint,
    input  wire [3:0]  in_length,
    input  wire [63:0] in_payload
);
    localparam [1:0] J = 0;
    localparam [2:0] NONE = 0, EXPECT_OUT = 1, EXPECT_SETUP = 2,
                     EXPECT_ACK0 = 3, EXPECT_ACK1 = 4;
    localparam [3:0] OUT = 4'h1, ACK = 4'h2, DATA0 = 4'h3,
                     IN = 4'h9, NAK = 4'ha, DATA1 = 4'hb, SETUP = 4'hd;

    wire rx_sop, rx_idle, rx_done, rx_valid;
    wire [3:0] rx_pid, rx_length;
    wire [10:0] rx_token;
    wire [63:0] rx_payload;
    wire tx_eop;

    reg [2:0] transaction;
    reg [8:0] age;
    reg sop_in_window;
    reg [1:0] in_full, in_toggle;
    reg out_toggle;
    reg [3:0] in_length0, in_length1;
    reg [63:0] in_data0, in_data1;
    reg [5:0] reply_wait;
    reg [3:0] reply_pid;
    reg reply_has_data, reply_endpoint;

    wire match_address = rx_token[6:0] == address;
    wire [3:0] endpoint = rx_token[10:7];
    wire tx_start = reply_wait == 1 && rx_idle && !drive && !bus_reset;

    assign in_ready = !in_full[in_endpoint] && in_length <= 8;
    usb_ls_rx rx (
        .clk(clk), .rst_n(rst_n), .line_in(drive ? J : line_in),
        .sop(rx_sop), .idle_j(rx_idle), .bus_reset(bus_reset),
        .packet_done(rx_done), .packet_valid(rx_valid), .pid(rx_pid),
        .token(rx_token), .length(rx_length), .payload(rx_payload)
    );
    usb_ls_tx tx (
        .clk(clk), .rst_n(rst_n && !bus_reset), .start(tx_start), .pid(reply_pid),
        .length(reply_endpoint ? in_length1 : in_length0),
        .payload(reply_endpoint ? in_data1 : in_data0),
        .drive(drive), .line_out(line_out), .eop(tx_eop)
    );

    always @(posedge clk) begin
        if (!rst_n || bus_reset) begin
            transaction <= NONE;
            age <= 0;
            sop_in_window <= 0;
            in_full <= 0;
            in_toggle <= 0;
            out_toggle <= 0;
            setup_valid <= 0;
            setup_payload <= 0;
            out_valid <= 0;
            out_length <= 0;
            out_payload <= 0;
            in_length0 <= 0;
            in_length1 <= 0;
            in_data0 <= 0;
            in_data1 <= 0;
            reply_wait <= 0;
            reply_pid <= 0;
            reply_has_data <= 0;
            reply_endpoint <= 0;
        end else begin
            if (age < 288)
                age <= age + 1'b1;
            if (rx_sop)
                sop_in_window <= age >= 32 && age < 288;

            if (setup_take)
                setup_valid <= 0;
            if (out_take)
                out_valid <= 0;
            if (in_commit && in_ready) begin
                in_full[in_endpoint] <= 1;
                if (in_endpoint) begin
                    in_length1 <= in_length;
                    in_data1 <= in_payload;
                end else begin
                    in_length0 <= in_length;
                    in_data0 <= in_payload;
                end
            end

            if (reply_wait != 0)
                reply_wait <= reply_wait - 1'b1;
            if (tx_eop && reply_has_data) begin
                transaction <= reply_endpoint ? EXPECT_ACK1 : EXPECT_ACK0;
                // The EOP pulse was registered on the preceding edge.
                age <= 2;
            end
            if (rx_done && reply_wait == 0 && !drive) begin
                transaction <= NONE;
                if (rx_valid) begin
                    case (rx_pid)
                        IN: if (match_address && endpoint <= 1) begin
                            reply_wait <= 63;
                            reply_endpoint <= endpoint[0];
                            reply_has_data <= in_full[endpoint[0]];
                            reply_pid <= in_full[endpoint[0]]
                                       ? (in_toggle[endpoint[0]] ? DATA1 : DATA0)
                                       : NAK;
                        end
                        OUT, SETUP: if (match_address && endpoint == 0) begin
                            transaction <= rx_pid == SETUP ? EXPECT_SETUP : EXPECT_OUT;
                            // The packet-complete pulse was registered one edge earlier.
                            age <= 2;
                        end
                        DATA0, DATA1: if (sop_in_window) begin
                            if (transaction == EXPECT_SETUP
                                    && rx_pid == DATA0 && rx_length == 8) begin
                                setup_valid <= 1;
                                setup_payload <= rx_payload;
                                out_valid <= 0;
                                in_full[0] <= 0;
                                in_toggle[0] <= 1;
                                out_toggle <= 1;
                                reply_pid <= ACK;
                                reply_has_data <= 0;
                                reply_wait <= 63;
                            end else if (transaction == EXPECT_OUT) begin
                                reply_pid <= ACK;
                                reply_has_data <= 0;
                                reply_wait <= 63;
                                if ((rx_pid == DATA1) == out_toggle) begin
                                    if (out_valid) begin
                                        reply_pid <= NAK;
                                    end else begin
                                        out_valid <= 1;
                                        out_length <= rx_length;
                                        out_payload <= rx_payload;
                                        out_toggle <= !out_toggle;
                                    end
                                end
                            end
                        end
                        ACK: if (sop_in_window) begin
                            if (transaction == EXPECT_ACK0) begin
                                in_full[0] <= 0;
                                in_toggle[0] <= !in_toggle[0];
                            end else if (transaction == EXPECT_ACK1) begin
                                in_full[1] <= 0;
                                in_toggle[1] <= !in_toggle[1];
                            end
                        end
                        default: transaction <= NONE;
                    endcase
                end
            end
        end
    end
endmodule
