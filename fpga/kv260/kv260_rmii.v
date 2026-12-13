// Internal common-clock RMII exercise. No Ethernet pins leave the fixture.
module kv260_rmii (
    input wire clk, resetn,
    input wire [9:0] control,
    output wire [31:0] observation
);
    wire [7:0] status, pins, oe;
    wire rst_n = resetn && control[3];
    wire rx_dv, tx_pass, tx_fail, overlapped;
    wire [1:0] rxd;
    wire tx_en = oe[2] && pins[2];

    tt_um_davis_lester_protocol_emulator engine (
        .clk(clk), .rst_n(rst_n), .ena(1'b1),
        .ui_in({3'b0, control[4], 1'b0, control[2:0]}), .uo_out(status),
        .uio_in({2'b0, rx_dv, rxd, 3'b0}), .uio_out(pins), .uio_oe(oe)
    );
    kv260_rmii_peer peer (
        .clk(clk), .resetn(rst_n && status[6]), .start(control[5]),
        .bad_fcs(control[6]), .wait_for_tx(control[7]), .pause_rx(control[9]), .tx_en(tx_en), .txd(pins[1:0]),
        .rx_dv(rx_dv), .rxd(rxd), .tx_pass(tx_pass), .tx_fail(tx_fail), .overlapped(overlapped)
    );

    reg [31:0] cycles;
    reg ownership_error;
    always @(posedge clk) begin
        if (!resetn) cycles <= 0;
        else cycles <= cycles + 1'b1;
        if (!rst_n) ownership_error <= 0;
        else if (status[6] && oe != 8'h07) ownership_error <= 1;
    end
    assign observation = control[8] ? cycles :
        {8'he8, 15'b0, overlapped, tx_en, ownership_error, status[6],
         tx_fail, tx_pass, rx_dv, status[3], status[0]};
endmodule
