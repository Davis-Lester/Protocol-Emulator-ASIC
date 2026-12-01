`default_nettype none

// Device policy for the vendor-defined, eight-byte HID input report.
module usb_hid_device(
    input wire clk, resetn,
    input wire [1:0] line_in,
    input wire [63:0] report,
    output wire drive,
    output wire [1:0] line_out
);
    // Descriptor byte zero is at the least significant end of each constant.
    localparam [271:0] DEVICE_BYTES = 272'h10000000100567812340800000002000112;
    localparam [5:0] DEVICE_LEN = 6'd18;
    localparam [271:0] CONFIG_BYTES = 272'ha000803810507001522010001112109000000030100000409328000010100220209;
    localparam [5:0] CONFIG_LEN = 6'd34;
    localparam [271:0] HID_BYTES = 272'h1522010001112109;
    localparam [5:0] HID_LEN = 6'd9;
    localparam [271:0] REPORT_BYTES = 272'hc002810895087500ff260015020901a10109ff0006;
    localparam [5:0] REPORT_LEN = 6'd21;
    wire bus_reset, setup_valid, out_valid, ready;
    wire [63:0] setup_packet;
    wire [1:0] acked;
    wire [3:0] unused_out_length;
    wire [63:0] unused_out_payload;
    wire [1:0] unused_in_available;
    reg [6:0] address, pending_address;
    reg change_address, configured, halted;
    reg [7:0] idle_rate;
    reg [24:0] idle_ticks;
    reg [63:0] queued_report, last_report;
    reg have_report, report_pending;

    wire [7:0] kind = setup_packet[7:0], request = setup_packet[15:8];
    wire [15:0] value = setup_packet[31:16], idx = setup_packet[47:32];
    wire [15:0] requested = setup_packet[63:48];
    localparam [3:0] REJECT=0, READ_DATA=1, ADDRESS=2, CONFIGURE=3,
                     INTERFACE=4, HALT=5, IDLE_RATE=6;
    reg [3:0] action;
    reg [271:0] response;
    reg [5:0] size;
    always @* begin
        response = 0;
        size = 0;
        action = REJECT;
        case ({kind, request})
            16'h8006, 16'h8106: if (idx == 0) begin
                case ({kind,value})
                    24'h800100: begin response=DEVICE_BYTES; size=DEVICE_LEN; end
                    24'h800200: begin response=CONFIG_BYTES; size=CONFIG_LEN; end
                    24'h812100: begin response=HID_BYTES; size=HID_LEN; end
                    24'h812200: begin response=REPORT_BYTES; size=REPORT_LEN; end
                    default: size=0;
                endcase
                if (size != 0) action = READ_DATA;
            end
            16'h0005: if (!configured && value < 128 && idx == 0 && requested == 0)
                action = ADDRESS;
            16'h0009: if (address != 0 && value <= 1 && idx == 0 && requested == 0)
                action = CONFIGURE;
            16'h8008: if (address != 0 && value == 0 && idx == 0 && requested == 1) begin
                action=READ_DATA; size=1; response[0]=configured;
            end
            16'h8000,16'h8100,16'h8200:
                if (address != 0 && requested == 2 && value == 0 &&
                    ((kind == 8'h80 && idx == 0) ||
                     (kind == 8'h81 && configured && idx == 0) ||
                     (kind == 8'h82 && (idx == 0 || idx == 16'h80 || (configured && idx == 16'h81))))) begin
                    action=READ_DATA; size=2; response[0]=(idx == 16'h81 && halted);
                end
            16'h0201,16'h0203: if (configured && value == 0 && idx == 16'h81 && requested == 0)
                action=HALT;
            16'h810a: if (configured && value == 0 && idx == 0 && requested == 1) begin
                action=READ_DATA; size=1;
            end
            16'h010b: if (configured && value == 0 && idx == 0 && requested == 0)
                action=INTERFACE;
            16'ha101: if (configured && value == 16'h0100 && idx == 0 && requested != 0) begin
                action=READ_DATA; size=8; response[63:0]=report;
            end
            16'ha102: if (configured && value == 0 && idx == 0 && requested == 1) begin
                action=READ_DATA; size=1; response[7:0]=idle_rate;
            end
            16'h210a: if (configured && value[7:0] == 0 && idx == 0 && requested == 0)
                action=IDLE_RATE;
            default: action=REJECT;
        endcase
    end

    localparam [1:0] FINISHED=0, SEND=1, WAIT_ACK=2, STATUS_OUT=3;
    reg [1:0] phase;
    reg read_transfer, more_zlp, final_data;
    reg [271:0] bytes_left;
    reg [5:0] remaining;
    wire commit0 = phase == SEND && !setup_valid && !out_valid;
    wire configure = setup_valid && (action == CONFIGURE || action == INTERFACE);
    wire halt_update = setup_valid && action == HALT;
    wire enable_value = action == INTERFACE || value[0];
    wire idle_due = idle_rate != 0 && idle_ticks >= idle_rate * 25'd96000;
    wire commit1 = configured && !halted && !report_pending && !configure && !halt_update &&
                   (!have_report || last_report != report || idle_due);
    wire [3:0] chunk = remaining > 8 ? 4'd8 : remaining[3:0];

    usb_ls_device #(.HID_CONTROL(1)) engine(
        .clk(clk), .rst_n(resetn), .line_in(line_in), .address(address),
        .drive(drive), .line_out(line_out), .bus_reset(bus_reset),
        .setup_valid(setup_valid), .setup_take(setup_valid), .setup_payload(setup_packet),
        .out_valid(out_valid), .out_take(out_valid),
        .out_length(unused_out_length), .out_payload(unused_out_payload),
        .in_commit(commit0 || commit1), .in_endpoint(!commit0), .in_ready(ready),
        .in_length(commit0 ? chunk : 4'd8), .in_payload(commit0 ? bytes_left[63:0] : report),
        .in_available(unused_in_available), .in_acked(acked),
        .control_stall(setup_valid && action == REJECT),
        .control_status_ready(final_data), .ep1_configure(configure), .ep1_enable(enable_value),
        .ep1_halt_update(halt_update), .ep1_halt(request == 3)
    );
    always @(posedge clk) begin
        if (!resetn || bus_reset) begin
            address <= 0;
            configured <= 0;
            halted <= 0;
            change_address <= 0;
            pending_address <= 0;
            phase <= FINISHED;
            read_transfer <= 0;
            final_data <= 0;
            remaining <= 0;
            bytes_left <= 0;
            more_zlp <= 0;
            have_report <= 0;
            report_pending <= 0;
            last_report <= 0;
            queued_report <= 0;
            idle_rate <= 0;
            idle_ticks <= 0;
        end else begin
            if (!(&idle_ticks)) idle_ticks <= idle_ticks + 1'b1;
            if (configure || halt_update) begin
                report_pending <= 0;
                have_report <= 0;
                if (configure) begin
                    configured <= enable_value;
                    halted <= 0;
                end else halted <= request == 3;
            end else if (acked[1]) begin
                report_pending <= 0;
                last_report <= queued_report;
                have_report <= 1;
                idle_ticks <= 0;
            end else if (!commit0 && commit1 && ready) begin
                queued_report <= report;
                report_pending <= 1;
            end
            if (setup_valid) begin
                change_address <= action == ADDRESS;
                pending_address <= value[6:0];
                final_data <= 0;
                phase <= action == REJECT ? FINISHED : SEND;
                read_transfer <= action == READ_DATA && requested != 0;
                bytes_left <= response;
                remaining <= requested < {10'b0,size} ? requested[5:0] : size;
                more_zlp <= action == READ_DATA && requested > {10'b0,size} && size[2:0] == 0;
                if (action == IDLE_RATE) begin
                    idle_rate <= value[15:8];
                    idle_ticks <= 0;
                end
            end else if (out_valid) begin
                phase <= FINISHED;
                final_data <= 0;
            end else if (commit0 && ready) begin
                bytes_left <= bytes_left >> 64;
                remaining <= remaining - {2'b0,chunk};
                final_data <= read_transfer && remaining <= 8 && !more_zlp;
                if (remaining <= 8) more_zlp <= 0;
                phase <= WAIT_ACK;
            end else if (phase == WAIT_ACK && acked[0]) begin
                if (!read_transfer) begin
                    if (change_address) address <= pending_address;
                    change_address <= 0;
                    phase <= FINISHED;
                end else phase <= final_data ? STATUS_OUT : SEND;
            end
        end
    end
endmodule
