`default_nettype none
`timescale 1ns / 1ps

/* This testbench just instantiates the module and makes some convenient wires
   that can be driven / tested by the cocotb test.py.
*/
module tb ();

  // Dump the signals to a FST file. You can view it with gtkwave or surfer.
`ifndef QUESTA_STANDALONE
`ifndef GL_SHARD
  initial begin
    $dumpfile("tb.fst");
    $dumpvars(0, tb);
    #1;
  end
`endif

`endif

  // Wire up the inputs and outputs:
  reg clk;
  reg rst_n;
  reg ena;
  reg [7:0] ui_in;
  reg [7:0] uio_in;
  wire [7:0] uo_out;
  wire [7:0] uio_out;
  wire [7:0] uio_oe;
  reg spi_checking = 0, target_miso = 0;
  reg jtag_checking = 0, tap_tdo = 0;
  wire target_miso_delayed;
  assign #315 target_miso_delayed = target_miso;
  reg tap_tdo_delayed = 0;
  always @(tap_tdo) tap_tdo_delayed <= #315 tap_tdo;
  reg i2c_checking = 0, target_sda_low = 0, target_scl_low = 0;
  reg ps2_active = 0, ps2_echo_active = 0;
  wire bus_sda, bus_scl;
  wire sda_released = !(uio_oe[3] || target_sda_low);
  wire scl_released = !(uio_oe[2] || target_scl_low);
  // Sink immediately. Pull-ups take two falling clock samples to reach
  // logic high (75 ns for a release on a rising engine edge).
  reg [1:0] sda_rise = 3, scl_rise = 3;
  always @(negedge clk or negedge sda_released)
    if (!sda_released) sda_rise <= 0; else sda_rise <= {sda_rise[0], 1'b1};
  always @(negedge clk or negedge scl_released)
    if (!scl_released) scl_rise <= 0; else scl_rise <= {scl_rise[0], 1'b1};
  assign bus_sda = sda_rise[1];
  assign bus_scl = scl_rise[1];
  reg p7_feedback = 0;
  always @(negedge clk) p7_feedback <= uio_oe[7] && uio_out[7];
  reg swd_checking = 0, swd_target_oe = 0, swd_target_bit = 0;
  wire swd_clock = uio_oe[3] && uio_out[3];
  wire swd_line = uio_oe[2] ? uio_out[2] : swd_target_oe ? swd_target_bit : 1'b1;
  wire serial_input = jtag_checking ? tap_tdo_delayed
                    : spi_checking ? target_miso_delayed : uio_in[2];
  wire [7:0] protocol_inputs = (i2c_checking || ps2_active || ps2_echo_active) ? {p7_feedback, uio_in[6:4], bus_sda, bus_scl, uio_in[1:0]}
                           : swd_checking ? {uio_in[7:4], swd_clock, swd_line, uio_in[1:0]}
                           : {uio_in[7:3], serial_input, uio_in[1:0]};

  // Declare the cocotb start signal before checker port connections (Icarus).
  reg start_tests = 0;
  wire byte_packet_done, autonomous_tx_done;
`ifdef GL_SHARD
  generate if (`GL_SHARD >= 20 && `GL_SHARD < 30) begin : crc_shard
`ifdef QUESTA_STANDALONE
    byte_spi_tb crc_packet_check(.start(1'b1),.done(byte_packet_done));
`else
    byte_spi_tb crc_packet_check(.start(start_tests),.done(byte_packet_done));
`endif
  end else begin : no_crc
    assign byte_packet_done=1'b1;
  end endgenerate
`else
`ifdef QUESTA_STANDALONE
  byte_spi_tb crc_packet_check(.start(1'b1),.done(byte_packet_done));
`else
  byte_spi_tb crc_packet_check(.start(start_tests),.done(byte_packet_done));
`endif
`endif
`ifdef GL_SHARD
  generate if (`GL_SHARD >= 30) begin : autonomous_tx_shard
`endif
`ifdef QUESTA_STANDALONE
    tx_spi_tb autonomous_tx_check(.start(1'b1),.done(autonomous_tx_done));
`else
    tx_spi_tb autonomous_tx_check(.start(start_tests),.done(autonomous_tx_done));
`endif
`ifdef GL_SHARD
  end else begin : no_autonomous_tx
    assign autonomous_tx_done=1'b1;
  end endgenerate
`endif
`ifdef GL_SHARD
  generate if (`GL_SHARD < 20) begin : engine_shard
`endif
`ifdef ENGINE_ONLY_EQUIV
  reg [4:0] ignored_inputs=0;
  always @(negedge clk) ignored_inputs<=ignored_inputs+5'd13;
  wire [7:0] engine_host_inputs={ignored_inputs,ui_in[2:0]};
  wire [7:0] ref_uo,ref_out,ref_oe;
  reference_full_top reference_project(.clk(clk),.rst_n(rst_n),.ena(ena),
    .ui_in({5'd0,ui_in[2:0]}),.uio_in(protocol_inputs),.uo_out(ref_uo),.uio_out(ref_out),.uio_oe(ref_oe));
  integer reference_cycles=0;
  always @(negedge clk) begin
    #1;
    if({uo_out,uio_out,uio_oe} !== {ref_uo,ref_out,ref_oe})$fatal(1,"Engine-only reference pin mismatch");
    reference_cycles=reference_cycles+1;
  end
`else
  wire [7:0] engine_host_inputs=ui_in;
`endif
  tt_um_davis_lester_protocol_emulator user_project (
      .ui_in  (engine_host_inputs),    // Dedicated inputs
      .uo_out (uo_out),   // Dedicated outputs
      .uio_in (protocol_inputs),
      .uio_out(uio_out),  // IOs: Output path
      .uio_oe (uio_oe),   // IOs: Enable path (active high: 0=input, 1=output)
      .ena    (ena),      // enable - goes high when design is selected
      .clk    (clk),      // clock
      .rst_n  (rst_n)     // not reset
  );

`ifdef GL_SHARD
  end else begin : no_engine
    assign uo_out=0;
    assign uio_out=0;
    assign uio_oe=0;
  end endgenerate
`endif

  `include "engine_checks.vh"
endmodule

`define BYTE_SPI_EMBEDDED
`include "byte_spi_tb.sv"
`include "tx_spi_tb.sv"
`undef BYTE_SPI_EMBEDDED
