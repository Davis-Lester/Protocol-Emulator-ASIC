// Board-side test peer for the single-drop DPIDR programs. Sample the actual
// engine pins on SWCLK rises, using only the shared fixture clock.
module kv260_swd_peer #(parameter START_SELECTED = 0) (
    input wire clk, resetn, swclk, host_oe, host_bit,
    input wire [2:0] scenario,
    output reg drive, output wire data_bit,
    output reg error, output reg [3:0] completed, output reg selected
);
    localparam [31:0] ID = 32'h2ba01477;
    reg clock_prev;
    reg [6:0] edge_index;
    reg [15:0] key;
    reg [7:0] request;
    reg [35:0] response;
    reg [5:0] remaining;
    wire wait_ack = scenario == 2 || (scenario == 1 && completed == 0);
    wire [2:0] ack = wait_ack ? 3'b010 : scenario == 3 ? 3'b100 : 3'b001;
    wire [6:0] reply_end = ack == 1 ? 103 : 70; // Return turnaround edge.
    assign data_bit = response[0];

    always @(posedge clk) begin
        if (!resetn) begin
            clock_prev <= 0;
            selected <= START_SELECTED != 0;
            edge_index <= 0;
            completed <= 0;
            drive <= 0;
            error <= 0;
            remaining <= 0;
            response <= 0;
            key <= 0;
            request <= 0;
        end else begin
            clock_prev <= swclk;
            if (drive && host_oe) error <= 1;
            if (swclk && !clock_prev) begin
                edge_index <= edge_index + 1'b1;
                if (!selected) begin
                    if (!host_oe || (edge_index < 56 && !host_bit)) error <= 1;
                    if (edge_index >= 56) key <= {key[14:0],host_bit};
                    if (edge_index == 71) begin
                        if ({key[14:0],host_bit} == 16'b0111_1001_1110_0111)
                            selected <= 1;
                        else error <= 1;
                        edge_index <= 0;
                    end
                end else if (edge_index < 66) begin
                    if (!host_oe) error <= 1;
                    if (edge_index < 58) begin
                        if (host_bit != (edge_index < 56)) error <= 1;
                    end else begin
                        request <= {host_bit,request[7:1]};
                        if (edge_index == 65 && {host_bit,request[7:1]} != 8'ha5)
                            error <= 1;
                    end
                end else if (edge_index <= reply_end) begin
                    if (host_oe) error <= 1;
                    if (edge_index == 66 && !error) begin
                        response <= {((^ID) ^ (scenario == 4)), ID, ack};
                        remaining <= ack == 1 ? 36 : 3;
                        drive <= 1;
                    end else if (remaining != 0) begin
                        remaining <= remaining - 1'b1;
                        response <= response >> 1;
                        drive <= remaining > 1;
                    end
                end else begin
                    if (!host_oe || host_bit) error <= 1;
                    if (edge_index == reply_end + 7'd8) begin
                        completed <= completed + 1'b1;
                        edge_index <= 0;
                    end
                end
            end
        end
    end
endmodule
