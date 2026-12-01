module usb_ls_rx (
    input  wire        clk,
    input  wire        rst_n,
    input  wire [1:0]  line_in,
    output wire        sop,
    output wire        idle_j,
    output reg         bus_reset,
    output reg         packet_done,
    output reg         packet_valid,
    output reg  [3:0]  pid,
    output wire [10:0] token,
    output reg  [3:0]  length,
    output reg  [63:0] payload
);
    localparam [1:0] J = 0, K = 1, SE0 = 2, SE1 = 3;

    (* ASYNC_REG = "TRUE" *) reg [1:0] line_meta, line_sync;
    reg [1:0] last_line, sampled_line;
    reg receiving, malformed;
    reg [6:0] se0_ticks, edge_ticks;
    reg [3:0] sample_ticks, byte_count;
    reg [2:0] ones, bit_index;
    reg [6:0] serial_byte;
    reg [15:0] crc;

    wire bit_value = line_sync == sampled_line;
    wire [7:0] assembled_byte = {bit_value, serial_byte};
    wire is_token = pid == 4'h1 || pid == 4'h9 || pid == 4'hd;
    wire is_data = pid == 4'h3 || pid == 4'hb;
    wire is_handshake = pid == 4'h2 || pid == 4'ha || pid == 4'he;
    wire crc_feedback = crc[0] ^ bit_value;
    wire valid_body = (is_token && byte_count == 4 && crc == 16'h0006)
                   || (is_data && byte_count >= 4 && crc == 16'hb001)
                   || (is_handshake && byte_count == 2);

    assign token = payload[10:0];
    assign sop = !receiving && se0_ticks == 0 && last_line == J && line_sync == K;
    assign idle_j = !receiving && se0_ticks == 0 && line_sync == J;

    always @(posedge clk) begin
        if (!rst_n) begin
            line_meta <= J;
            line_sync <= J;
        end else begin
            line_meta <= line_in;
            line_sync <= line_meta;
        end
    end

    always @(posedge clk) begin
        if (!rst_n) begin
            last_line <= J;
            sampled_line <= J;
            receiving <= 0;
            malformed <= 0;
            bus_reset <= 0;
            packet_done <= 0;
            packet_valid <= 0;
            se0_ticks <= 0;
            edge_ticks <= 0;
            sample_ticks <= 0;
            byte_count <= 0;
            ones <= 0;
            bit_index <= 0;
            serial_byte <= 0;
            crc <= 0;
            pid <= 0;
            length <= 0;
            payload <= 0;
        end else begin
            last_line <= line_sync;
            bus_reset <= 0;
            packet_done <= 0;
            packet_valid <= 0;

            if (line_sync == SE0) begin
                if (se0_ticks < 72)
                    se0_ticks <= se0_ticks + 1'b1;
                if (se0_ticks == 71) begin
                    bus_reset <= 1;
                    receiving <= 0;
                end
            end else if (se0_ticks != 0) begin
                se0_ticks <= 0;
                receiving <= 0;
                if (receiving) begin
                    packet_done <= 1;
                    packet_valid <= !malformed && line_sync == J
                                 && se0_ticks >= 16 && se0_ticks <= 40
                                 && bit_index == 0 && ones != 6 && valid_body;
                    length <= is_data ? byte_count - 4'd4 : 4'd0;
                end
            end else if (sop) begin
                receiving <= 1;
                malformed <= 0;
                sample_ticks <= 7;
                edge_ticks <= 0;
                sampled_line <= J;
                byte_count <= 0;
                ones <= 0;
                bit_index <= 0;
                serial_byte <= 0;
                crc <= 0;
                pid <= 0;
            end else if (receiving && !malformed) begin
                if (line_sync == SE1) begin
                    malformed <= 1;
                end else if (line_sync != last_line) begin
                    edge_ticks <= 0;
                    sample_ticks <= 7;
                end else if (edge_ticks == 127) begin
                    malformed <= 1;
                end else begin
                    edge_ticks <= edge_ticks + 1'b1;
                    if (sample_ticks != 0) begin
                        sample_ticks <= sample_ticks - 1'b1;
                    end else begin
                        sample_ticks <= 15;
                        sampled_line <= line_sync;
                        if (ones == 6) begin
                            // A stuffed zero affects the line decoder only.
                            ones <= 0;
                            if (bit_value)
                                malformed <= 1;
                        end else begin
                            ones <= bit_value ? ones + 1'b1 : 3'd0;
                            serial_byte <= assembled_byte[7:1];
                            bit_index <= bit_index + 1'b1;
                            if (byte_count >= 2 && (is_token || is_data))
                                crc <= (crc >> 1) ^ (crc_feedback
                                     ? (is_token ? 16'h0014 : 16'ha001) : 16'd0);
                            if (bit_index == 7) begin
                                if (byte_count == 12) begin
                                    malformed <= 1;
                                end else begin
                                    byte_count <= byte_count + 1'b1;
                                    if (byte_count == 0 && assembled_byte != 8'h80)
                                        malformed <= 1;
                                    if (byte_count == 1) begin
                                        pid <= assembled_byte[3:0];
                                        if (assembled_byte[7:4] != ~assembled_byte[3:0])
                                            malformed <= 1;
                                        case (assembled_byte[3:0])
                                            4'h1, 4'h9, 4'hd: crc <= 16'h001f;
                                            4'h3, 4'hb: crc <= 16'hffff;
                                            default: crc <= 0;
                                        endcase
                                    end
                                    // Only the low length bytes are valid for DATA.
                                    if (byte_count >= 2 && byte_count < 10)
                                        payload[{(byte_count[2:0] - 3'd2), 3'b000} +: 8]
                                            <= assembled_byte;
                                end
                            end
                        end
                    end
                end
            end
        end
    end
endmodule
