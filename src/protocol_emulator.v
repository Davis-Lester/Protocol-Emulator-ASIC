`default_nettype none

module tt_um_davis_lester_protocol_emulator #(
    parameter ENABLE_PACKED_SERIAL = 1,
    parameter ENABLE_TIMED_RX = 1,
    parameter ENABLE_AUTONOMOUS_RX = 1,
    parameter ENABLE_PACKET_OPS = 1,
    parameter FPGA_SYNC_RESET = 0,
    parameter ENABLE_BYTE_OPS = 1,
    parameter ENABLE_AUTONOMOUS_TX = 1
) (
    input wire [7:0] ui_in, output wire [7:0] uo_out,
    input wire [7:0] uio_in, output wire [7:0] uio_out, output wire [7:0] uio_oe,
    input wire ena, input wire clk, input wire rst_n
);
    // A deselection disarms the chip, even between system-clock edges.
    // The host must clock reset low while selected to arm it again.
    reg armed;
    always @(posedge clk or negedge ena)
        if (!ena) armed <= 1'b0;
        else if (!rst_n) armed <= 1'b1;

    wire reset_request_n = rst_n && ena && armed;
    (* async_reg = "true" *) reg [1:0] reset_pipe;
    generate if (FPGA_SYNC_RESET != 0) begin : fpga_reset
        // Board fixture only: reset controls are sampled by the running PL
        // clock. Keep combinational reset requests off FPGA async reset pins.
        always @(posedge clk)
            if (!reset_request_n) reset_pipe <= 0;
            else reset_pipe <= {reset_pipe[0], 1'b1};
    end else begin : asic_reset
        always @(posedge clk or negedge reset_request_n)
            if (!reset_request_n) reset_pipe <= 0;
            else reset_pipe <= {reset_pipe[0], 1'b1};
    end endgenerate
    wire active = reset_pipe[1];

    wire request;
    wire [7:0] command, length;
    wire [31:0] payload;
    wire [63:0] response;
    wire [63:0] engine_response;
    wire miso, running, fault, tx_ready, rx_valid;
    wire [7:0] pin_out, pin_oe;
    reg usb_mode, rmii_mode;
    // The mode strap is stable while the chip is held in reset.
    always @(posedge clk)
        if (!rst_n) begin
            usb_mode <= ui_in[3];
            rmii_mode <= ui_in[4] && !ui_in[3];
        end

    wire usb_active = active && usb_mode;
    wire [63:0] usb_response, usb_report;
    wire [7:0] usb_out;
    wire [1:0] line_out;
    wire usb_drive;
    wire vp = uio_in[4], vm = uio_in[5];
    // Low-speed J=01, K=10, SE0=00, SE1=11 on {VP,VM}.
    wire [1:0] line_in = {vp == vm, vp};
    assign usb_out = {1'b0, 1'b1, 3'b000, !usb_drive,
                      line_out[1] == line_out[0], line_out[0]};
    wire rmii_active = active && rmii_mode;
    // Capture synchronous PHY inputs together before decode and packet storage.
    reg [3:0] rmii_inputs;
    always @(posedge clk)
        if (!rmii_active) rmii_inputs <= 0;
        else rmii_inputs <= uio_in[6:3];
    wire [63:0] rmii_response;
    wire rmii_tx_en, rmii_tx_ready, rmii_tx_busy, rmii_tx_done;
    wire rmii_tx_write, rmii_tx_commit, rmii_tx_abort, rmii_rx_release, rmii_rx_pending;
    wire [1:0] rmii_txd;
    wire [2:0] rmii_rx_drop;
    wire [6:0] rmii_rx_index, rmii_rx_length;
    wire [7:0] rmii_tx_data, rmii_rx_data;
    wire _unused_rmii_commit_error;
    assign response = usb_mode ? usb_response : rmii_mode ? rmii_response : engine_response;

    rmii_packet_spi rmii_host (
        .clk(clk), .rst_n(rmii_active), .request(request), .command(command),
        .length(length), .payload(payload), .response(rmii_response),
        .tx_ready(rmii_tx_ready), .tx_busy(rmii_tx_busy), .tx_done(rmii_tx_done),
        .tx_write(rmii_tx_write), .tx_commit(rmii_tx_commit), .tx_abort(rmii_tx_abort),
        .tx_data(rmii_tx_data), .rx_pending(rmii_rx_pending), .rx_length(rmii_rx_length),
        .rx_data(rmii_rx_data), .rx_drop(rmii_rx_drop),
        .rx_release(rmii_rx_release), .rx_index(rmii_rx_index)
    );
    rmii_mac rmii (
        .clk(clk), .rst_n(rmii_active), .rx_dv(rmii_inputs[2]), .rxd(rmii_inputs[1:0]),
        .rx_er(rmii_inputs[3]), .tx_en(rmii_tx_en), .txd(rmii_txd),
        .tx_write(rmii_tx_write), .tx_data(rmii_tx_data), .tx_commit(rmii_tx_commit),
        .tx_abort(rmii_tx_abort), .tx_ready(rmii_tx_ready), .tx_busy(rmii_tx_busy),
        .tx_done(rmii_tx_done), .tx_commit_error(_unused_rmii_commit_error),
        .rx_release(rmii_rx_release), .rx_index(rmii_rx_index), .rx_data(rmii_rx_data),
        .rx_pending(rmii_rx_pending), .rx_length(rmii_rx_length), .rx_drop(rmii_rx_drop)
    );

    usb_report_spi usb_host (
        .clk(clk), .rst_n(usb_active), .request(request), .command(command),
        .length(length), .payload(payload), .response(usb_response), .report(usb_report)
    );
    usb_hid_device usb (
        .clk(clk), .resetn(usb_active), .line_in(line_in), .report(usb_report),
        .drive(usb_drive), .line_out(line_out)
    );

    protocol_spi host (
        .clk(clk), .rst_n(active), .host_pins(ui_in[2:0]), .miso(miso),
        .request(request), .command(command), .length(length), .payload(payload),
        .response(response)
    );
    protocol_core #(
        .ENABLE_PACKED_SERIAL(ENABLE_PACKED_SERIAL), .ENABLE_TIMED_RX(ENABLE_TIMED_RX),
        .ENABLE_AUTONOMOUS_RX(ENABLE_AUTONOMOUS_RX), .ENABLE_PACKET_OPS(ENABLE_PACKET_OPS),
        .ENABLE_BYTE_OPS(ENABLE_BYTE_OPS), .ENABLE_AUTONOMOUS_TX(ENABLE_AUTONOMOUS_TX)
    ) engine (
        .clk(clk), .rst_n(active), .request(request && !usb_mode && !rmii_mode), .command(command),
        .length(length), .payload(payload), .response(engine_response),
        .pin_in(uio_in), .rx_valid(rx_valid),
        .running(running), .fault(fault), .tx_ready(tx_ready), .pin_out(pin_out), .pin_oe(pin_oe)
    );

    wire enabled = active && reset_request_n;
    assign uio_out = enabled ? (usb_mode ? usb_out :
                               rmii_mode ? {5'b0, rmii_tx_en, rmii_txd} : pin_out) : 8'b0;
    assign uio_oe  = enabled ? (usb_mode ? 8'h47 : rmii_mode ? 8'h07 : pin_oe) : 8'b0;
    assign uo_out  = enabled ? (usb_mode ? {7'b0010000, miso}
                               : rmii_mode ? {1'b0, 1'b1, 1'b0, rmii_tx_ready, rmii_rx_pending, 2'b00, miso}
                               : {3'b0, tx_ready, rx_valid, fault, running, miso}) : 8'b0;
    wire _unused = &{1'b0, ui_in[7:5]};
endmodule
