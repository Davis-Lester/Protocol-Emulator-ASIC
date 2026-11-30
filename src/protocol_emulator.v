`default_nettype none

module tt_um_davis_lester_protocol_emulator (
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
    always @(posedge clk or negedge reset_request_n)
        if (!reset_request_n) reset_pipe <= 0;
        else reset_pipe <= {reset_pipe[0], 1'b1};
    wire active = reset_pipe[1];

    wire request;
    wire [7:0] command, length;
    wire [31:0] payload;
    wire [63:0] response;
    wire [63:0] engine_response;
    wire miso, running, fault, tx_ready, rx_valid;
    wire [7:0] pin_out, pin_oe;
    reg usb_mode;
    // The mode strap is stable while the chip is held in reset.
    always @(posedge clk)
        if (!rst_n) usb_mode <= ui_in[3];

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
    assign response = usb_mode ? usb_response : engine_response;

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
    protocol_core engine (
        .clk(clk), .rst_n(active), .request(request && !usb_mode), .command(command),
        .length(length), .payload(payload), .response(engine_response),
        .pin_in(uio_in), .rx_valid(rx_valid),
        .running(running), .fault(fault), .tx_ready(tx_ready), .pin_out(pin_out), .pin_oe(pin_oe)
    );

    wire enabled = active && reset_request_n;
    assign uio_out = enabled ? (usb_mode ? usb_out : pin_out) : 8'b0;
    assign uio_oe  = enabled ? (usb_mode ? 8'h47 : pin_oe) : 8'b0;
    assign uo_out  = enabled ? (usb_mode ? {7'b0010000, miso}
                                        : {3'b0, tx_ready, rx_valid, fault, running, miso}) : 8'b0;
    wire _unused = &{1'b0, ui_in[7:4]};
endmodule
