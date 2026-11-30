module usb_ls_tx (
    input  wire        clk,
    input  wire        rst_n,
    input  wire        start,
    input  wire [3:0]  pid,
    input  wire [3:0]  length,
    input  wire [63:0] payload,
    output reg         drive,
    output reg  [1:0]  line_out,
    output reg         eop
);
    localparam [1:0] J = 0, K = 1, SE0 = 2;
    localparam [2:0] SYNC = 0, PID_BYTE = 1, DATA = 2, CRC_LO = 3,
                     CRC_HI = 4, END_DATA = 5, END_SE0 = 6, END_J = 7;

    reg [2:0] phase, bit_index, ones;
    reg [4:0] wait_ticks;
    reg [7:0] serial_byte, pid_byte;
    reg [3:0] bytes_left;
    reg [63:0] data_shift;
    reg [15:0] crc;
    reg send_data;

    wire [1:0] toggled_line = line_out == J ? K : J;
    wire [15:0] next_crc = (crc >> 1)
                         ^ ((crc[0] ^ serial_byte[0]) ? 16'ha001 : 16'd0);

    always @(posedge clk) begin
        if (!rst_n) begin
            drive <= 0;
            line_out <= J;
            eop <= 0;
            phase <= SYNC;
            bit_index <= 0;
            ones <= 0;
            wait_ticks <= 0;
            serial_byte <= 0;
            pid_byte <= 0;
            bytes_left <= 0;
            data_shift <= 0;
            crc <= 0;
            send_data <= 0;
        end else begin
            eop <= 0;
            if (!drive) begin
                if (start) begin
                    drive <= 1;
                    line_out <= K;
                    phase <= SYNC;
                    bit_index <= 1;
                    ones <= 0;
                    wait_ticks <= 15;
                    serial_byte <= 8'h40; // SYNC with the first zero already sent.
                    pid_byte <= {~pid, pid};
                    bytes_left <= length;
                    data_shift <= payload;
                    crc <= 16'hffff;
                    send_data <= pid == 4'h3 || pid == 4'hb;
                end
            end else if (wait_ticks != 0) begin
                wait_ticks <= wait_ticks - 1'b1;
            end else if (ones == 6) begin
                // Insert a zero even when the previous bit completed the CRC.
                line_out <= toggled_line;
                ones <= 0;
                wait_ticks <= 15;
            end else if (phase == END_DATA) begin
                line_out <= SE0;
                phase <= END_SE0;
                wait_ticks <= 31;
            end else if (phase == END_SE0) begin
                line_out <= J;
                phase <= END_J;
                wait_ticks <= 15;
                eop <= 1;
            end else if (phase == END_J) begin
                drive <= 0;
            end else begin
                wait_ticks <= 15;
                if (!serial_byte[0])
                    line_out <= toggled_line;
                ones <= serial_byte[0] ? ones + 1'b1 : 3'd0;
                serial_byte <= serial_byte >> 1;
                bit_index <= bit_index + 1'b1;
                if (phase == DATA)
                    crc <= next_crc;
                if (bit_index == 7) begin
                    case (phase)
                        SYNC: begin
                            serial_byte <= pid_byte;
                            phase <= PID_BYTE;
                        end
                        PID_BYTE: begin
                            if (!send_data) begin
                                phase <= END_DATA;
                            end else if (bytes_left == 0) begin
                                serial_byte <= 0;
                                phase <= CRC_LO;
                            end else begin
                                serial_byte <= data_shift[7:0];
                                data_shift <= data_shift >> 8;
                                phase <= DATA;
                            end
                        end
                        DATA: begin
                            bytes_left <= bytes_left - 1'b1;
                            if (bytes_left == 1) begin
                                serial_byte <= ~next_crc[7:0];
                                phase <= CRC_LO;
                            end else begin
                                serial_byte <= data_shift[7:0];
                                data_shift <= data_shift >> 8;
                            end
                        end
                        CRC_LO: begin
                            serial_byte <= ~crc[15:8];
                            phase <= CRC_HI;
                        end
                        CRC_HI: phase <= END_DATA;
                        default: phase <= END_DATA;
                    endcase
                end
            end
        end
    end
endmodule
