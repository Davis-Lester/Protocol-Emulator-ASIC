// FPGA-only peers. The emulator is programmed through its usual SPI pins.
`default_nettype none
module kv260_packed (
    input wire clk, resetn,
    input wire [8:0] control, output wire [31:0] observation
);
    wire [7:0] status, pins, oe;
    wire rst_n = resetn && control[3];
    wire use_swd = control[5];
    wire peer_resetn = rst_n && control[4];
    wire [2:0] scenario = control[8:6];
    wire serial_clk = oe[3] && pins[3];
    wire cs_n = !oe[0] || pins[0];
    wire swd_drive, swd_data, swd_error, swd_selected;
    wire [3:0] swd_completed;
    kv260_swd_peer #(.START_SELECTED(1)) swd(
        clk, peer_resetn && use_swd, serial_clk, oe[2], pins[2],
        scenario, swd_drive, swd_data, swd_error, swd_completed, swd_selected
    );

    wire [3:0] header = scenario == 0 ? 4'ha : scenario == 1 ? 4'h5 : 4'h0;
    wire [7:0] expected = scenario == 0 ? 8'h96 : 8'h69;
    reg clock_prev, cs_prev;
    reg [4:0] edges;
    reg [7:0] reply;
    reg done, error;
    wire reply_input = edges < 4 ? header[~edges[1:0]] : 1'b0;
    always @(posedge clk) begin
        if (!peer_resetn || use_swd) begin
            clock_prev <= 0;
            cs_prev <= 1;
            edges <= 0;
            reply <= 0;
            done <= 0;
            error <= 0;
        end else begin
            clock_prev <= serial_clk;
            cs_prev <= cs_n;
            if (!cs_n && !clock_prev && serial_clk) begin
                edges <= edges + 1'b1;
                if (edges >= 4) reply <= {reply[6:0], pins[1]};
                if (done || !oe[1] || oe[2]) error <= 1;
            end
            if (cs_n && !cs_prev) begin
                done <= 1;
                if (scenario < 2) begin
                    if (edges != 12 || reply != expected) error <= 1;
                end else if (edges != 4) error <= 1;
            end
        end
    end

    wire swdio = oe[2] ? pins[2] : swd_drive ? swd_data : 1'b1;
    tt_um_davis_lester_protocol_emulator engine (
        .clk(clk), .ena(1'b1), .rst_n(rst_n),
        .ui_in({5'b0,control[2:0]}), .uo_out(status),
        .uio_in({4'b0,serial_clk,(use_swd ? swdio : reply_input),2'b0}),
        .uio_out(pins), .uio_oe(oe)
    );

    reg [21:0] ticks;
    always @(posedge clk) begin
        if (!resetn) ticks <= 0;
        else ticks <= ticks + 1'b1;
    end
    assign observation = {4'hc, ticks[21:10], (use_swd ? {4'b0,swd_completed} : reply),
                          |oe, (use_swd ? swd_error : error),
                          (use_swd ? swd_selected : done), status[4:0]};
endmodule
`default_nettype wire
