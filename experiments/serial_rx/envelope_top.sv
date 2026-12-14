module envelope_top(
    input wire clk, rst_n, request,
    input wire [7:0] command, length, pin_in,
    input wire [31:0] payload,
    output wire [63:0] response,
    output wire [7:0] pin_out, pin_oe, fault_code, receive_flags,
    output wire running
);
    wire fault, rx_valid, tx_ready;
    protocol_core #(.ENABLE_PACKED_SERIAL(1),.ENABLE_TIMED_RX(1),.ENABLE_AUTONOMOUS_RX(1)) core(
        .clk(clk),.rst_n(rst_n),.request(request),.command(command),.length(length),
        .payload(payload),.response(response),.pin_in(pin_in),
        .pin_out(pin_out),.pin_oe(pin_oe),.running(running),.fault(fault),
        .rx_valid(rx_valid),.tx_ready(tx_ready));
    assign fault_code=core.fault_code;
    assign receive_flags=core.timed_rx_flags;
endmodule
