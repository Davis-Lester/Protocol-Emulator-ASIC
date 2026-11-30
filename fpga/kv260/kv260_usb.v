module kv260_usb(
    input wire clk, resetn,
    input wire [2:0] control,
    output wire [31:0] observation
);
    localparam [2:0] IDLE=0, PLAY=1, DRAIN=2, PASS=3, FAIL=4;
    reg [2:0] state;
    reg [31:0] clock_count;
    reg [15:0] pc, tick_in_word, checked_pc;
    reg [2:0] expected_d, fail_actual, fail_expected;
    reg compare_valid;
    wire [24:0] word;
    wire [15:0] last;
    wire [63:0] report;
    wire last_tick = tick_in_word == word[15:0];
    wire advance = state == PLAY && last_tick && pc != last;
    wire [15:0] rom_addr = !resetn || !control[0] ? 16'd0 : (advance ? pc + 1'b1 : pc);
    usb_peer_rom peer(.clk(clk), .addr(rom_addr), .word(word), .last(last),
                      .report_id(word[23:21]), .report(report));
    wire drive;
    wire [1:0] line_out;
    wire device_resetn = resetn && control[0] && state == PLAY && !word[24];
    usb_hid_fixture_device device(.clk(clk), .resetn(device_resetn), .line_in(word[17:16]),
                                  .report(report), .drive(drive), .line_out(line_out));
    // Negative control flips J/K at the monitor on the first driven symbol.
    wire [2:0] actual = drive ? {1'b0, line_out ^ {1'b0,control[1]}} : 3'd4;
    assign observation = control[2] ? clock_count :
        {8'hd6, fail_actual, fail_expected, state == FAIL, state == PASS, checked_pc};
    always @(posedge clk) begin
        if (!resetn) clock_count <= 0;
        else clock_count <= clock_count + 1'b1;
        if (!resetn || !control[0]) begin
            state <= IDLE;
            tick_in_word <= 0;
            pc <= 0;
            checked_pc <= 0;
            compare_valid <= 0;
            expected_d <= 4;
            fail_actual <= 0;
            fail_expected <= 0;
        end else if (compare_valid && actual != expected_d) begin
            state <= FAIL;
            compare_valid <= 0;
            fail_actual <= actual;
            fail_expected <= expected_d;
        end else begin
            compare_valid <= state == PLAY;
            case (state)
                IDLE: state <= PLAY;
                PLAY: begin
                    expected_d <= word[20:18];
                    checked_pc <= pc;
                    if (last_tick) begin
                        tick_in_word <= 0;
                        if (pc == last) state <= DRAIN;
                        else pc <= pc + 1'b1;
                    end else tick_in_word <= tick_in_word + 1'b1;
                end
                DRAIN: state <= PASS;
                default: ;
            endcase
        end
    end
endmodule
