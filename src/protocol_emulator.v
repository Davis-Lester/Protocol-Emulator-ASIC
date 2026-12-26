`default_nettype none

module tt_um_davis_lester_protocol_emulator #(
    parameter ENABLE_PACKED_SERIAL = 1,
    parameter ENABLE_TIMED_RX = 1,
    parameter ENABLE_AUTONOMOUS_RX = 1,
    parameter ENABLE_PACKET_OPS = 1,
    parameter FPGA_SYNC_RESET = 0,
    parameter ENABLE_BYTE_OPS = 1,
    parameter ENABLE_AUTONOMOUS_TX = 1,
    // Isolated store-gds build with the queued, FOLD and host storage features.
    parameter ENABLE_QUEUED_TRANSFER = 1,
    parameter ENABLE_FOLD = 1,
    parameter ENABLE_HOST_STORAGE = 1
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

    // ui_in[7:3] are ignored, including the former reset mode straps.
    wire request;
    wire [7:0] command,length;
    wire [31:0] payload;
    wire [63:0] response,engine_response;
    wire miso,running,fault,tx_ready,rx_valid;
    wire [7:0] pin_out,pin_oe;
    assign response=engine_response;
    protocol_spi host (
        .clk(clk), .rst_n(active), .host_pins(ui_in[2:0]), .miso(miso),
        .request(request), .command(command), .length(length), .payload(payload),
        .response(response)
    );
    protocol_core #(
        .ENABLE_PACKED_SERIAL(ENABLE_PACKED_SERIAL), .ENABLE_TIMED_RX(ENABLE_TIMED_RX),
        .ENABLE_AUTONOMOUS_RX(ENABLE_AUTONOMOUS_RX), .ENABLE_PACKET_OPS(ENABLE_PACKET_OPS),
        .ENABLE_BYTE_OPS(ENABLE_BYTE_OPS), .ENABLE_AUTONOMOUS_TX(ENABLE_AUTONOMOUS_TX),
        .ENABLE_QUEUED_TRANSFER(ENABLE_QUEUED_TRANSFER), .ENABLE_FOLD(ENABLE_FOLD),
        .ENABLE_HOST_STORAGE(ENABLE_HOST_STORAGE)
    ) engine (
        .clk(clk), .rst_n(active), .request(request), .command(command),
        .length(length), .payload(payload), .response(engine_response),
        .pin_in(uio_in), .rx_valid(rx_valid),
        .running(running), .fault(fault), .tx_ready(tx_ready), .pin_out(pin_out), .pin_oe(pin_oe)
    );

    wire enabled=active && reset_request_n;
    assign uio_out=enabled ? pin_out : 8'b0;
    assign uio_oe=enabled ? pin_oe : 8'b0;
    assign uo_out=enabled ? {3'b0,tx_ready,rx_valid,fault,running,miso} : 8'b0;
    wire _unused=&{1'b0,ui_in[7:3]};
endmodule
