`default_nettype none
// Board-only independent UART source and checker; production RTL is unchanged.
module kv260_packet(input wire clk, resetn, input wire [19:0] control,
                    output wire [31:0] observation);
    `include "packet_vectors.vh"
    wire rst_n = resetn && control[3];
    wire enabled = rst_n && control[4];
    wire [15:0] scenario = {12'd0,control[9:6]};
    wire [15:0] period = bit_period(scenario);
    wire [15:0] target = source_length(scenario);
    reg [31:0] ticks, last_launch, first_launch, last_reply;
    reg [15:0] sent, completed, mismatches, delay_count, drain;
    reg [19:0] min_latency, max_latency;
    reg [9:0] frame;
    reg [3:0] bits_left, slot;
    reg [7:0] rx_delay, shift;
    reg error;
    wire [24:0] next_word = source_rom(source_start(scenario)+sent);
    wire [24:0] active_word = source_rom(source_start(scenario)+sent-16'd1);
    wire peer_line = bits_left == 0 ? 1'b1 : frame[0];
    wire source_done = sent == target && bits_left == 0 && delay_count == 0;
    wire done = drain == 20000;
    wire [7:0] status, pins, oe;
    wire tx_line = oe[1] ? pins[1] : 1'b1;
    wire [31:0] latency = ticks-last_launch;
    always @(posedge clk) begin
        if (!resetn) ticks <= 0; else ticks <= ticks+1'b1;
        if (!enabled) begin
            frame <= 10'h3ff; delay_count <= {13'd0,control[12:10]}*16'd23;
            bits_left <= 0; sent <= 0; drain <= 0;
            last_launch <= 0; first_launch <= 0;
        end else begin
            if (source_done && !done) drain <= drain+1'b1;
            if (delay_count != 0) delay_count <= delay_count-1'b1;
            else if (bits_left != 0) begin
                frame <= {1'b1,frame[9:1]}; bits_left <= bits_left-1'b1;
                delay_count <= bits_left==1 ? (active_word[24:9]==0 ? 16'd0 : active_word[24:9]-16'd1) : period-16'd1;
                if (bits_left==1 && active_word[24:9]==0 && sent<target) begin
                    frame <= {next_word[8:0],1'b0}; bits_left <= 10;
                    delay_count <= period-16'd1; sent <= sent+1'b1; last_launch <= ticks;
                end
            end else if (sent<target) begin
                frame <= {next_word[8:0],1'b0}; bits_left <= 10;
                delay_count <= period-16'd1; sent <= sent+1'b1; last_launch <= ticks;
                if (sent==0) first_launch <= ticks;
            end
        end
        if (!enabled) begin
            slot <= 0; rx_delay <= 0; shift <= 0; completed <= 0;
            mismatches <= 0; error <= 0; min_latency <= 20'hfffff;
            max_latency <= 0; last_reply <= 0;
        end else begin
            if (|oe[7:2] || oe[0]) error <= 1;
            if (slot==0) begin
                if (!tx_line) begin
                    slot <= 1; rx_delay <= 86;
                    // Clean cases: checksum byte start -> first reply start.
                    if (reply_first(reply_start(scenario)+completed)) begin
                        if (latency < {12'd0,min_latency}) min_latency <= latency[19:0];
                        if (latency > {12'd0,max_latency}) max_latency <= latency[19:0];
                    end
                end
            end else if (rx_delay != 0) rx_delay <= rx_delay-1'b1;
            else begin
                rx_delay <= 173; slot <= slot+1'b1;
                case(slot)
                    1: if (tx_line) begin slot <= 0; error <= 1; end
                    10: begin
                        slot <= 0; completed <= completed+1'b1; last_reply <= ticks;
                        if (!tx_line || completed>=reply_length(scenario) ||
                            shift!=reply_rom(reply_start(scenario)+completed)) begin
                            mismatches <= mismatches+1'b1; error <= 1;
                        end
                    end
                    default: shift <= {tx_line ^ (control[5] && slot==5),shift[7:1]};
                endcase
            end
        end
    end
    tt_um_davis_lester_protocol_emulator #(.FPGA_SYNC_RESET(1),.ENABLE_BYTE_OPS(1)) engine(
        .clk(clk),.ena(1'b1),.rst_n(rst_n),.ui_in({5'd0,control[2:0]}),
        .uo_out(status),.uio_in({5'd0,peer_line,2'd0}),.uio_out(pins),.uio_oe(oe));
    wire [31:0] elapsed = completed==0 ? 32'd0 : last_reply-first_launch;
    wire [19:0] page = control[19:16]==1 ? {4'd0,sent} :
                       control[19:16]==2 ? {4'd0,completed} :
                       control[19:16]==3 ? {4'd0,mismatches} :
                       control[19:16]==4 ? (completed==0 ? 20'd0 : min_latency) :
                       control[19:16]==5 ? max_latency :
                       control[19:16]==6 ? elapsed[19:0] :
                       control[19:16]==7 ? {8'd0,elapsed[31:20]} :
                       {ticks[21:10],completed[7:0]};
    assign observation = {4'ha,page,done,error,1'b0,status[4:0]};
endmodule
