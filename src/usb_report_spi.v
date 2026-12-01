`default_nettype none

module usb_report_spi (
    input wire clk, rst_n, request,
    input wire [7:0] command, length,
    input wire [31:0] payload,
    output wire [63:0] response,
    output reg [63:0] report
);
    localparam STAGE = 8'h40, COMMIT = 8'h41;
    localparam OK = 8'd0, BAD_COMMAND = 8'd1, BAD_LENGTH = 8'd2, BAD_STATE = 8'd3;
    reg staged;
    reg [31:0] low_bytes;
    wire [7:0] status = command != STAGE && command != COMMIT ? BAD_COMMAND :
                        length != 4 ? BAD_LENGTH :
                        command == COMMIT && !staged ? BAD_STATE : OK;
    assign response = {status, 56'b0};

    // SPI arrives most-significant byte first. HID sends byte zero first.
    wire [31:0] report_bytes = {payload[7:0], payload[15:8], payload[23:16], payload[31:24]};
    always @(posedge clk) begin
        if (!rst_n) begin
            staged <= 0;
            low_bytes <= 0;
            report <= 0;
        end else if (request && status == OK) begin
            staged <= command == STAGE;
            if (command == STAGE) low_bytes <= report_bytes;
            else report <= {report_bytes, low_bytes};
        end
    end
endmodule
