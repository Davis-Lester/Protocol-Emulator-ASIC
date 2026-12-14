`default_nettype none
module kv260_autonomous(
    input wire clk, resetn,
    input wire [8:0] control,
    output wire [31:0] observation
);
    wire rst_n = resetn && control[3];
    wire [7:0] status, pins, oe;
    wire peer_enabled = rst_n && control[4];
    wire [2:0] scenario = control[8:6];
    wire [15:0] period = scenario == 1 ? 16'd177 : 16'd174;
    wire tx_line = oe[1] ? pins[1] : 1'b1;
    reg [9:0] frame;
    reg [15:0] tx_delay;
    reg [3:0] tx_bits;
    reg [1:0] sent;
    reg [15:0] age;
    wire peer_line = tx_bits == 0 ? 1'b1 : frame[0];

    always @(posedge clk) begin
        if (!peer_enabled) begin
            frame <= 10'h3ff;
            tx_delay <= 0;
            tx_bits <= 0;
            sent <= 0;
            age <= 0;
        end else begin
            if (age != 16'hffff) age <= age + 1'b1;
            if (tx_delay != 0) tx_delay <= tx_delay - 1'b1;
            else if (tx_bits != 0) begin
                frame <= {1'b1, frame[9:1]};
                tx_bits <= tx_bits - 1'b1;
                tx_delay <= period - 1'b1;
            end else if (scenario != 3 && sent < (scenario == 2 ? 1 : 3)) begin
                frame <= {scenario != 2, (sent == 1 ? 8'h11 : 8'ha5), 1'b0};
                tx_bits <= 10;
                tx_delay <= period - 1'b1;
                sent <= sent + 1'b1;
            end
        end
    end

    reg [3:0] rx_slot;
    reg [7:0] rx_delay, shift, completed;
    reg error;
    wire [7:0] expected = completed == 1 ? 8'hee : scenario == 1 ? 8'h5a : 8'ha5;
    always @(posedge clk) begin
        if (!peer_enabled) begin
            rx_slot <= 0;
            rx_delay <= 0;
            shift <= 0;
            completed <= 0;
            error <= 0;
        end else begin
            if (|oe[7:2] || oe[0]) error <= 1;
            if (rx_slot == 0) begin
                if (!tx_line) begin
                    rx_slot <= 1;
                    rx_delay <= 86;
                end
            end else if (rx_delay != 0) rx_delay <= rx_delay - 1'b1;
            else begin
                rx_delay <= 173;
                rx_slot <= rx_slot + 1'b1;
                case (rx_slot)
                    1: if (tx_line) begin rx_slot <= 0; error <= 1; end
                    10: begin
                        rx_slot <= 0;
                        completed <= completed + 1'b1;
                        if (!tx_line || shift != expected || completed >= 3 || scenario >= 2)
                            error <= 1;
                    end
                    default: shift <= {tx_line ^ (control[5] && rx_slot == 5), shift[7:1]};
                endcase
            end
        end
    end
    wire done = scenario < 2 ? completed == 3 : age >= 7000;
    tt_um_davis_lester_protocol_emulator engine(
        .clk(clk), .ena(1'b1), .rst_n(rst_n), .ui_in({5'd0,control[2:0]}),
        .uo_out(status), .uio_in({5'd0,peer_line,2'd0}), .uio_out(pins), .uio_oe(oe));
    reg [21:0] ticks;
    always @(posedge clk)
        if (!resetn) ticks <= 0; else ticks <= ticks + 1'b1;
    assign observation = {4'ha,ticks[21:10],completed,done,error,1'b0,status[4:0]};
endmodule
