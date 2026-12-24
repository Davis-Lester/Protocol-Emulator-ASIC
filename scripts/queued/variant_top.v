`default_nettype none
module tt_um_davis_lester_protocol_emulator (
 input wire [7:0] ui_in, output wire [7:0] uo_out,
 input wire [7:0] uio_in, output wire [7:0] uio_out,uio_oe,
 input wire ena,clk,rst_n);
 queued_candidate_impl #(
 .ENABLE_PACKED_SERIAL(1),
 .ENABLE_TIMED_RX(1),
 .ENABLE_AUTONOMOUS_RX(1),
 .ENABLE_PACKET_OPS(1),
 .ENABLE_BYTE_OPS(1),
 .ENABLE_AUTONOMOUS_TX(1),
 .FPGA_SYNC_RESET(0),
 .ENABLE_QUEUED_TRANSFER(1)
 ) candidate(.ui_in(ui_in),.uo_out(uo_out),.uio_in(uio_in),.uio_out(uio_out),.uio_oe(uio_oe),.ena(ena),.clk(clk),.rst_n(rst_n));
endmodule
`default_nettype wire
