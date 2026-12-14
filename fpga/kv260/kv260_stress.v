`default_nettype none
// Independent pin-level source/checker. All intervals are fixture clocks.
module kv260_stress(input wire clk, resetn, input wire [15:0] control,
                    output wire [31:0] observation);
    wire rst_n = resetn && control[3];
    wire enabled = rst_n && control[4];
    wire [3:0] scenario = control[9:6];
    wire recovery = scenario[3];
    wire [15:0] period = !recovery && scenario == 4 ? 16'd168 :
                         !recovery && scenario == 5 ? 16'd181 : 16'd174;
    wire [15:0] gap = recovery ? 16'd25 : scenario == 2 ? 16'd3 :
                      scenario == 3 ? 16'd0 : scenario == 4 || scenario == 5 ? 16'd200 : 16'd25;
    wire [15:0] target = recovery ? 16'd64 : scenario == 6 ? 16'd1 : 16'd2000;
    function [7:0] pattern(input [15:0] index);
        reg [15:0] mixed;
        begin
            mixed = (index * 16'd73) ^ (index >> 3);
            case (index)
                0: pattern = 8'ha5;
                1: pattern = 8'h00;
                2: pattern = 8'hff;
                3: pattern = 8'h55;
                4: pattern = 8'haa;
                default: pattern = mixed[7:0];
            endcase
        end
    endfunction
    reg [9:0] frame;
    reg [15:0] delay_count, sent, completed, mismatches;
    reg [3:0] bits_left, slot;
    reg [7:0] rx_delay, shift;
    reg [15:0] drain;
    reg error;
    wire peer_line = bits_left == 0 ? 1'b1 : frame[0];
    wire source_done = sent == target && bits_left == 0 && delay_count == 0;
    wire done = drain == 20000;
    wire [7:0] status, pins, oe;
    wire tx_line = oe[1] ? pins[1] : 1'b1;
    always @(posedge clk) begin
        if (!enabled) begin
            frame <= 10'h3ff;
            delay_count <= {13'd0,control[12:10]} * 16'd23;
            bits_left <= 0; sent <= 0; drain <= 0;
        end else begin
            if (source_done && !done) drain <= drain + 1'b1;
            if (delay_count != 0) delay_count <= delay_count - 1'b1;
            else if (bits_left != 0) begin
                frame <= {1'b1,frame[9:1]};
                bits_left <= bits_left - 1'b1;
                // One clock is spent launching the following frame.
                delay_count <= bits_left == 1 ? (gap == 0 ? 16'd0 : gap - 1'b1) : period - 1'b1;
                if (bits_left == 1 && gap == 0 && sent < target) begin
                    frame <= {1'b1,pattern(sent),1'b0};
                    bits_left <= 10; delay_count <= period - 1'b1;
                    sent <= sent + 1'b1;
                end
            end else if (sent < target) begin
                frame <= {!(scenario == 6),pattern(sent),1'b0};
                bits_left <= 10; delay_count <= period - 1'b1;
                sent <= sent + 1'b1;
            end
        end
    end
    always @(posedge clk) begin
        if (!enabled) begin
            slot <= 0; rx_delay <= 0; shift <= 0;
            completed <= 0; mismatches <= 0; error <= 0;
        end else begin
            if (|oe[7:2] || oe[0]) error <= 1;
            if (slot == 0) begin
                if (!tx_line) begin slot <= 1; rx_delay <= 86; end
            end else if (rx_delay != 0) rx_delay <= rx_delay - 1'b1;
            else begin
                rx_delay <= 173;
                slot <= slot + 1'b1;
                case (slot)
                    1: if (tx_line) begin slot <= 0; error <= 1; end
                    10: begin
                        slot <= 0; completed <= completed + 1'b1;
                        if (!tx_line || shift != pattern(completed) || completed >= target) begin
                            mismatches <= mismatches + 1'b1; error <= 1;
                        end
                    end
                    default: shift <= {tx_line ^ (control[5] && slot == 5),shift[7:1]};
                endcase
            end
        end
    end
    tt_um_davis_lester_protocol_emulator engine(
        .clk(clk),.ena(1'b1),.rst_n(rst_n),.ui_in({5'd0,control[2:0]}),
        .uo_out(status),.uio_in({5'd0,peer_line,2'd0}),.uio_out(pins),.uio_oe(oe));
    reg [21:0] ticks;
    always @(posedge clk) if (!resetn) ticks <= 0; else ticks <= ticks + 1'b1;
    wire [19:0] page = control[15:14] == 1 ? {4'd0,sent} :
                       control[15:14] == 2 ? {4'd0,completed} :
                       control[15:14] == 3 ? {4'd0,mismatches} :
                       {ticks[21:10],completed[7:0]};
    assign observation = {4'h9,page,done,error,1'b0,status[4:0]};
endmodule
