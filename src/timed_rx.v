// Experiment. The input is supplied by an existing pin synchronizer.
// Configure bit_ticks (4..65535), width_minus_one and idle_level while disabled.
module timed_rx (
    input wire clk,
    input wire rst_n,
    input wire enable,
    input wire discard,
    input wire pin_sample,
    input wire [15:0] bit_ticks,
    input wire [2:0] width_minus_one,
    input wire idle_level,
    input wire take,
    output wire valid,
    output wire [7:0] data,
    output reg [1:0] count,
    output reg framing_error,
    output reg overrun
);
    localparam WAIT_IDLE = 3'd0, WAIT_START = 3'd1, QUALIFY = 3'd2,
               SAMPLE_DATA = 3'd3, SAMPLE_STOP = 3'd4;
    reg [2:0] state, bit_index;
    reg [15:0] remaining;
    reg [7:0] shift, first, second;

    wire sample_bit = pin_sample == idle_level;
    wire done = enable && state == SAMPLE_STOP && remaining == 0;
    wire pop = enable && take && valid;
    wire push = done && sample_bit && (count < 2 || pop);
    assign valid = count != 0;
    assign data = first;

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            state <= WAIT_IDLE;
            bit_index <= 0;
            remaining <= 0;
            shift <= 0;
            count <= 0;
            first <= 0;
            second <= 0;
            framing_error <= 0;
            overrun <= 0;
        end else if (!enable || discard) begin
            // Explicit discard matches model reset followed by this edge's
            // idle qualification. Profile/ownership live in the parent core.
            state <= enable && discard && sample_bit ? WAIT_START : WAIT_IDLE;
            count <= 0;
            framing_error <= 0;
            overrun <= 0;
        end else begin
            case (state)
                WAIT_IDLE:
                    if (sample_bit) state <= WAIT_START;
                WAIT_START:
                    if (!sample_bit) begin
                        state <= QUALIFY;
                        remaining <= (bit_ticks >> 1) - 1'b1;
                    end
                default: begin
                    if (remaining != 0) remaining <= remaining - 1'b1;
                    else begin
                        remaining <= bit_ticks - 1'b1;
                        case (state)
                            QUALIFY: begin
                                state <= sample_bit ? WAIT_START : SAMPLE_DATA;
                                shift <= 0;
                                bit_index <= 0;
                            end
                            SAMPLE_DATA: begin
                                shift[bit_index] <= sample_bit;
                                bit_index <= bit_index + 1'b1;
                                if (bit_index == width_minus_one) state <= SAMPLE_STOP;
                            end
                            default: begin
                                state <= sample_bit ? WAIT_START : WAIT_IDLE;
                                if (!sample_bit) framing_error <= 1;
                                if (sample_bit && !push) overrun <= 1;
                            end
                        endcase
                    end
                end
            endcase

            if (pop && count == 2) first <= second;
            if (push) begin
                if (count == 0 || (count == 1 && pop)) first <= shift;
                else second <= shift;
            end
            case ({push, pop})
                2'b10: count <= count + 1'b1;
                2'b01: count <= count - 1'b1;
                default: ;
            endcase
        end
    end
endmodule
