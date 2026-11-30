module usb_ls_device #(
    parameter HID_CONTROL = 0
) (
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
    input  wire [63:0] in_payload,
    input  wire        control_stall,
    input  wire        control_status_ready,
    input  wire        ep1_configure,
    input  wire        ep1_enable,
    input  wire        ep1_halt_update,
    input  wire        ep1_halt,
    output wire [1:0]  in_available,
    output reg  [1:0]  in_acked
);
    localparam [1:0] J = 0;
    localparam [2:0] NONE = 0, EXPECT_OUT = 1, EXPECT_SETUP = 2,
                     EXPECT_ACK0 = 3, EXPECT_ACK1 = 4;
    localparam [3:0] OUT = 4'h1, ACK = 4'h2, DATA0 = 4'h3,
                     IN = 4'h9, NAK = 4'ha, DATA1 = 4'hb, SETUP = 4'hd, STALL = 4'he;
    localparam MANAGED = HID_CONTROL != 0;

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
    reg control_stalled, control_final_sent, ep1_enabled, ep1_halted;

    wire match_address = rx_token[6:0] == address;
    wire [3:0] endpoint = rx_token[10:7];
    wire ep0_stalled_now = MANAGED && (control_stalled || control_stall);
    wire ep1_enabled_now = !MANAGED || (ep1_configure ? ep1_enable : ep1_enabled);
    wire ep1_halted_now = MANAGED && !ep1_configure
                         && (ep1_halt_update ? ep1_halt : ep1_halted);
    wire [1:0] discard_in = {
        MANAGED && (ep1_configure || ep1_halt_update), MANAGED && control_stall
    };
    wire discard_reply = reply_has_data && discard_in[reply_endpoint];
    wire tx_start = reply_wait == 1 && rx_idle && !drive && !bus_reset && !discard_reply;
    wire token_stalled = endpoint[0] ? ep1_halted_now : ep0_stalled_now;
    wire token_has_data = in_full[endpoint[0]] && !discard_in[endpoint[0]] && !token_stalled;

    assign in_available = ~in_full;
    assign in_ready = in_available[in_endpoint] && in_length <= 8 && !discard_in[in_endpoint]
                      && (in_endpoint ? ep1_enabled_now && !ep1_halted_now : !ep0_stalled_now);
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
        in_acked <= 0;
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
            control_stalled <= 0;
            control_final_sent <= 0;
            ep1_enabled <= 0;
            ep1_halted <= 0;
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
            if (!MANAGED || !control_status_ready)
                control_final_sent <= 0;
            if (tx_eop && reply_has_data && !discard_reply) begin
                transaction <= reply_endpoint ? EXPECT_ACK1 : EXPECT_ACK0;
                // The EOP pulse was registered on the preceding edge.
                age <= 2;
                if (MANAGED && !reply_endpoint && control_status_ready)
                    control_final_sent <= 1;
            end
            if (discard_in[0]) begin
                control_stalled <= 1;
                in_full[0] <= 0;
                if (transaction == EXPECT_ACK0)
                    transaction <= NONE;
            end
            if (discard_in[1]) begin
                in_full[1] <= 0;
                if (transaction == EXPECT_ACK1)
                    transaction <= NONE;
                if (ep1_configure) begin
                    ep1_enabled <= ep1_enable;
                    ep1_halted <= 0;
                    in_toggle[1] <= 0;
                end else begin
                    ep1_halted <= ep1_halt;
                    if (!ep1_halt)
                        in_toggle[1] <= 0;
                end
            end
            if (discard_reply) begin
                reply_wait <= 0;
                reply_has_data <= 0;
            end
            if (rx_done && reply_wait == 0 && !drive) begin
                transaction <= NONE;
                if (rx_valid) begin
                    case (rx_pid)
                        IN: if (match_address && (endpoint == 0 || (endpoint == 1 && ep1_enabled_now))) begin
                            reply_wait <= 63;
                            reply_endpoint <= endpoint[0];
                            reply_has_data <= token_has_data;
                            if (token_stalled)
                                reply_pid <= STALL;
                            else
                                reply_pid <= token_has_data ? (in_toggle[endpoint[0]] ? DATA1 : DATA0) : NAK;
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
                                control_stalled <= 0;
                                control_final_sent <= 0;
                                reply_pid <= ACK;
                                reply_has_data <= 0;
                                reply_wait <= 63;
                            end else if (transaction == EXPECT_OUT) begin
                                reply_pid <= ACK;
                                reply_has_data <= 0;
                                reply_wait <= 63;
                                if (ep0_stalled_now) begin
                                    reply_pid <= STALL;
                                end else if ((rx_pid == DATA1) == out_toggle) begin
                                    if (out_valid || (MANAGED && !(control_status_ready && control_final_sent))) begin
                                        reply_pid <= NAK;
                                    end else if (MANAGED && rx_length != 0) begin
                                        reply_pid <= STALL;
                                        control_stalled <= 1;
                                        in_full[0] <= 0;
                                    end else begin
                                        out_valid <= 1;
                                        out_length <= rx_length;
                                        out_payload <= rx_payload;
                                        out_toggle <= !out_toggle;
                                        // Status OUT can complete a control read whose last IN ACK was lost.
                                        if (MANAGED) begin
                                            in_full[0] <= 0;
                                            control_final_sent <= 0;
                                        end
                                    end
                                end
                            end
                        end
                        ACK: if (sop_in_window) begin
                            if (transaction == EXPECT_ACK0 && in_full[0] && !discard_in[0]) begin
                                in_full[0] <= 0;
                                in_toggle[0] <= !in_toggle[0];
                                in_acked[0] <= 1;
                            end else if (transaction == EXPECT_ACK1 && in_full[1] && !discard_in[1]) begin
                                in_full[1] <= 0;
                                in_toggle[1] <= !in_toggle[1];
                                in_acked[1] <= 1;
                            end
                        end
                        default: transaction <= NONE;
                    endcase
                end
            end
        end
    end
endmodule
