`default_nettype none

module protocol_core #(
    parameter ENABLE_PACKED_SERIAL = 0,
    parameter ENABLE_TIMED_RX = 0,
    parameter ENABLE_AUTONOMOUS_RX = 0,
    parameter ENABLE_PACKET_OPS = 0,
    parameter ENABLE_BYTE_OPS = 0,
    parameter ENABLE_AUTONOMOUS_TX = 0,
    parameter ENABLE_QUEUED_TRANSFER = 0,
    parameter ENABLE_FOLD = 0,
    parameter ENABLE_HOST_STORAGE = 0
) (
    input wire clk, input wire rst_n,
    input wire request, input wire [7:0] command, input wire [7:0] length,
    input wire [31:0] payload, output wire [63:0] response,
    input wire [7:0] pin_in, output wire rx_valid,
    output reg running, output wire fault, output wire tx_ready,
    output wire [7:0] pin_out, output wire [7:0] pin_oe
);
    localparam STATUS = 8'h00, STOP = 8'h01, BEGIN_LOAD = 8'h02,
               WRITE_WORD = 8'h03, COMMIT_LOAD = 8'h04, CONFIG_OD = 8'h05,
               START = 8'h06, WRITE_TX = 8'h07, READ_RX = 8'h08, CLEAR = 8'h09,
               WRITE_TX_BURST = 8'h0a, READ_RX_BURST = 8'h0b,
               SERIAL_CAPS = 8'h0c, CONFIG_SERIAL = 8'h0d,
               CONFIG_TIMED_RX = 8'h0e, TIMED_RX_STATUS = 8'h0f, READ_TIMED_RX = 8'h10,
               CONFIG_TIMED_OWNER = 8'h11, CONFIG_PACKET_TIMEOUT = 8'h12,
               TX_CONFIG_HEAD=8'h13, TX_CONFIG_TIMING=8'h14, TX_CONFIG_COMMIT=8'h15,
               TX_DISABLE=8'h16, TX_STATUS=8'h17;
    localparam OK = 8'd0, BAD_COMMAND = 8'd1, BAD_LENGTH = 8'd2,
               BAD_STATE = 8'd3, BAD_COUNT = 8'd4, FIFO_FULL = 8'd5, FIFO_EMPTY = 8'd6;
    reg [23:0] memory [0:63];
    reg valid, loading;
    // The extra bit represents the completed 64-word load or past-end fetch.
    reg [6:0] word_count, write_index, pc;
    reg [7:0] fault_code;
    reg [7:0] tx_shift, rx_shift, loop_count;
    reg [7:0] rx_fifo [0:3];
    reg [1:0] rx_head, rx_tail;
    reg [2:0] rx_count;
    assign rx_valid = rx_count != 0;
    (* async_reg = "true" *) reg [7:0] pin_meta, pins;
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            pin_meta <= 0;
            pins <= 0;
        end else begin
            pin_meta <= pin_in;
            pins <= pin_meta;
        end
    end
    reg [7:0] tx_fifo [0:3];
    reg [1:0] tx_head, tx_tail;
    reg [2:0] tx_count;
    assign fault = |fault_code;
    reg [15:0] delay_left;
    reg serial_selected, serial_active, rx_parity;
    reg [15:0] serial_half_period, serial_timeout;
    reg [15:0] packet_timeout;
    reg [4:0] serial_edges_left;
    reg [1:0] serial_samples;
    reg [7:0] serial_tx, serial_rx;
    reg [7:0] out_latch, oe_latch, od_mask;
    wire atx_available=ENABLE_AUTONOMOUS_TX!=0 && ENABLE_PACKED_SERIAL!=0;
    reg atx_selected,atx_owner,atx_msb,atx_idle,atx_two_stop;
    reg [2:0] atx_pin;
    reg [3:0] atx_width;
    reg [1:0] atx_parity,atx_stage;
    reg [31:0] atx_header,atx_timing;
    reg [15:0] atx_ticks,atx_gap,atx_timeout,atx_wait;
    wire atx_configured=atx_available && atx_selected;
    wire [5:0] atx_count,atx_free;
    wire atx_busy,atx_drain,atx_level;
    localparam STORE_BEGIN=8'h24, STORE_COMMIT=8'h25, STORE_PLAY=8'h26, STORE_STATE=8'h27;
    localparam EMPTY=3'd0, UPLOAD=3'd1, READY=3'd2, BUFFER_RUN=3'd3, STREAM_RUN=3'd4;
    reg [2:0] store_owner;
    reg [4:0] store_size, store_filled;
    wire store_claimed = ENABLE_HOST_STORAGE != 0 && store_owner != EMPTY;
    wire stream_run = ENABLE_HOST_STORAGE != 0 && store_owner == STREAM_RUN;
    wire buffer_run = ENABLE_HOST_STORAGE != 0 && store_owner == BUFFER_RUN;
    assign tx_ready = store_claimed ? 1'b0 : atx_configured ? (running && !atx_owner && atx_free!=0) : tx_count < 4;
    wire [7:0] atx_mask=8'b1<<atx_pin;
    wire atx_drive=atx_configured && running;
    wire [7:0] legacy_pin_out = atx_drive ? ((out_latch & ~od_mask & ~atx_mask) | (atx_level ? atx_mask:8'd0)) : out_latch & ~od_mask;
    wire [7:0] legacy_pin_oe = (oe_latch & ~(out_latch & od_mask)) | (atx_drive ? atx_mask : 8'd0);
    wire fold_available = ENABLE_FOLD != 0 && ENABLE_PACKED_SERIAL != 0;
    wire q_available=ENABLE_QUEUED_TRANSFER!=0 && ENABLE_PACKED_SERIAL!=0;
    wire q_host_command=command>=8'h18 && command<=8'h1e;
    wire [7:0] q_status,q_owned,q_drive,q_out,q_data;
    wire [63:0] q_response;
    wire q_configured,q_bad,q_retire,q_read,q_busy;
    wire [3:0] q_pending,q_completed;
    wire [5:0] q_events;
    wire [15:0] q_wait;
    wire [2:0] q_reason;
    assign pin_out=(legacy_pin_out&~q_drive)|(q_out&q_drive);
    assign pin_oe=(legacy_pin_oe&~(q_configured && running ? q_owned:8'd0))|q_drive;
    wire [15:0] staged_ticks={atx_timing[23:16],atx_timing[31:24]};
    wire [15:0] staged_gap={atx_timing[7:0],atx_timing[15:8]};



    wire [2:0] write_count = command == WRITE_TX ? 3'd1 : length[2:0];
    wire [2:0] read_count = command == READ_RX ? 3'd1 : payload[2:0];
    wire [2:0] tx_free = 3'd4 - tx_count;
    wire [2:0] timed_rx_pin;
    wire timed_rx_valid;
    wire [7:0] timed_rx_data, timed_rx_flags;
    wire atx_config_bad=atx_header[31:24]!=1 || atx_header[23] ||
        atx_header[15:8]<5 || atx_header[15:8]>8 || atx_header[7:0]>2 || staged_ticks<4 ||
        od_mask[atx_header[18:16]] || (q_configured && q_owned[atx_header[18:16]]) || (timed_rx_flags[2] && atx_header[18:16]==timed_rx_pin);
    wire autonomous_available = ENABLE_AUTONOMOUS_RX != 0 && ENABLE_TIMED_RX != 0;
    wire packet_available = ENABLE_PACKET_OPS != 0 && ENABLE_PACKED_SERIAL != 0 && autonomous_available;
    wire byte_available = ENABLE_BYTE_OPS != 0 && packet_available;
    wire timed_take, packet_discard;
    wire store_available = ENABLE_HOST_STORAGE != 0 && byte_available && fold_available;
    wire store_block = command[7:2] == 6'h08;
    wire [7:0] store_len = store_block ? 8'd4 :
        (command == STORE_BEGIN || command == STORE_PLAY) ? 8'd1 : 8'd0;
    wire [7:0] store_count = command == STORE_PLAY ? {1'b0,payload[6:0]} : payload[7:0];
    reg [7:0] status;
    always @* begin
        status = OK;
        case (command)
            STATUS, STOP: if (length != 0) status = BAD_LENGTH;
            START, CLEAR, COMMIT_LOAD: begin
                if (length != 0) status = BAD_LENGTH;
                else if (running) status = BAD_STATE;
                else if (command == START && (!valid || fault || store_claimed)) status = BAD_STATE;
                else if (command == COMMIT_LOAD && (!loading || write_index != word_count))
                    status = BAD_STATE;
            end
            BEGIN_LOAD, CONFIG_OD: begin
                if (length != 1) status = BAD_LENGTH;
                else if (running) status = BAD_STATE;
                else if (command == CONFIG_OD && atx_configured && payload[{2'd0,atx_pin}]) status=BAD_STATE;
                else if(command==CONFIG_OD && q_configured && |(payload[7:0]&q_owned))status=BAD_STATE;
                else if (command == BEGIN_LOAD && (payload[7:0] == 0 || payload[7:0] > 64))
                    status = BAD_COUNT;
            end
            WRITE_WORD: begin
                if (length != 3) status = BAD_LENGTH;
                else if (running || !loading || write_index >= word_count) status = BAD_STATE;
            end
            WRITE_TX: begin
                if (length != 1) status = BAD_LENGTH;
                else if (store_claimed || (atx_configured && (!running || atx_owner))) status=BAD_STATE;
                else if (!tx_ready) status = FIFO_FULL;
            end
            READ_RX: begin
                if (length != 0) status = BAD_LENGTH;
                else if (!rx_valid) status = FIFO_EMPTY;
            end
            WRITE_TX_BURST: begin
                if (length == 0 || length > 4) status = BAD_LENGTH;
                else if (store_claimed || (atx_configured && (!running || atx_owner))) status=BAD_STATE;
                else if ({3'd0,write_count} > (atx_configured ? atx_free : {3'd0,tx_free})) status = FIFO_FULL;
            end
            READ_RX_BURST: begin
                if (length != 1) status = BAD_LENGTH;
                else if (payload[7:0] == 0 || payload[7:0] > 4) status = BAD_COUNT;
                else if (read_count > rx_count) status = FIFO_EMPTY;
            end
            SERIAL_CAPS: begin
                if (!ENABLE_PACKED_SERIAL) status = BAD_COMMAND;
                else if (length != 0) status = BAD_LENGTH;
            end
            CONFIG_SERIAL: begin
                if (!ENABLE_PACKED_SERIAL) status = BAD_COMMAND;
                else if (length != 4) status = BAD_LENGTH;
                else if (running) status = BAD_STATE;
                else if (payload[31:16] < 3 || payload[15:0] == 0) status = BAD_COUNT;
            end
            CONFIG_TIMED_RX: begin
                if (!ENABLE_TIMED_RX) status = BAD_COMMAND;
                else if (length != 3) status = BAD_LENGTH;
                else if (running) status = BAD_STATE;
                else if (payload[0] && payload[23:8] < 4) status = BAD_COUNT;
                else if (atx_configured && payload[0] && payload[3:1]==atx_pin) status=BAD_STATE;
                else if(q_configured && payload[0] && q_owned[payload[3:1]])status=BAD_STATE;
            end
            TIMED_RX_STATUS, READ_TIMED_RX: begin
                if (!ENABLE_TIMED_RX) status = BAD_COMMAND;
                else if (length != 0) status = BAD_LENGTH;
                else if (command == READ_TIMED_RX && timed_rx_flags[5]) status = BAD_STATE;
                else if (command == READ_TIMED_RX && !timed_rx_valid) status = FIFO_EMPTY;
            end
            CONFIG_PACKET_TIMEOUT: begin
                if (!packet_available) status = BAD_COMMAND;
                else if (length != 2) status = BAD_LENGTH;
                else if (running) status = BAD_STATE;
                else if (payload[15:0] == 0) status = BAD_COUNT;
            end
            CONFIG_TIMED_OWNER: begin
                if (!autonomous_available) status = BAD_COMMAND;
                else if (length != 1) status = BAD_LENGTH;
                else if (running) status = BAD_STATE;
                else if (payload[7:0] > 1) status = BAD_COUNT;
            end
            TX_CONFIG_HEAD,TX_CONFIG_TIMING,TX_CONFIG_COMMIT: begin
                if(!atx_available) status=BAD_COMMAND;
                else if(length!=(command==TX_CONFIG_COMMIT ? 2 : 4)) status=BAD_LENGTH;
                else if(running) status=BAD_STATE;
                else if(store_claimed) status=BAD_STATE;
                else if(command==TX_CONFIG_TIMING && atx_stage!=1) status=BAD_STATE;
                else if(command==TX_CONFIG_COMMIT && atx_stage!=2) status=BAD_STATE;
                else if(command==TX_CONFIG_COMMIT && atx_config_bad) status=BAD_COUNT;
            end
            TX_DISABLE,TX_STATUS: begin
                if(!atx_available) status=BAD_COMMAND;
                else if(length!=0) status=BAD_LENGTH;
                else if(command==TX_DISABLE && running) status=BAD_STATE;
            end
            8'h18,8'h19,8'h1a,8'h1b,8'h1c,8'h1d,8'h1e:status=q_status;
            8'h20,8'h21,8'h22,8'h23,STORE_BEGIN,STORE_COMMIT,STORE_PLAY,STORE_STATE: begin
                if (!store_available) status = BAD_COMMAND;
                else if (length != store_len) status = BAD_LENGTH;
                else if (!serial_selected) status = BAD_STATE;
                else if (command != STORE_STATE) begin
                    if (running) status = BAD_STATE;
                    else if ((command == STORE_BEGIN || command == STORE_PLAY) &&
                             (store_count == 0 || store_count > 16)) status = BAD_COUNT;
                    else if (!valid || fault || tx_count != 0 || atx_configured) status = BAD_STATE;
                    else if (store_block && (store_owner != UPLOAD || store_filled >= store_size ||
                             store_filled != {1'b0,command[1:0],2'b00})) status = BAD_STATE;
                    else if (command == STORE_COMMIT &&
                             (store_owner != UPLOAD || store_filled != store_size)) status = BAD_STATE;
                    else if (command == STORE_PLAY &&
                             (store_owner != READY || store_count[4:0] != store_size)) status = BAD_STATE;
                end
            end
            default: status = BAD_COMMAND;
        endcase
    end
    // STATUS snapshots state on the last request bit, before that edge executes.
    wire [7:0] flags = {4'b0, tx_ready, rx_valid, fault, running};
    wire [7:0] rx_first = rx_fifo[rx_head];
    wire [1:0] rx_next = rx_head + 2'd1;
    wire [1:0] rx_next2 = rx_head + 2'd2;
    wire [1:0] rx_next3 = rx_head + 2'd3;
    wire [7:0] rx_second = read_count >= 2 ? rx_fifo[rx_next] : 8'd0;
    wire [7:0] rx_third = read_count >= 3 ? rx_fifo[rx_next2] : 8'd0;
    wire [7:0] rx_fourth = read_count == 4 ? rx_fifo[rx_next3] : 8'd0;
    wire serial_enabled = ENABLE_PACKED_SERIAL != 0 && serial_selected;
    wire [7:0] isa_version = serial_enabled ? 8'd2 : 8'd1;
    assign response = q_host_command ? q_response : (command == STATUS && status == OK)
                    ? {OK, 8'd6, isa_version, flags, fault_code, 1'b0, pc,
                       5'b0, tx_count, 5'b0, rx_count}
                    : (command == STORE_STATE && status == OK)
                    ? {OK,8'd3,5'd0,store_owner,3'd0,store_size,3'd0,store_filled,24'd0}
                    : (command == SERIAL_CAPS && status == OK)
                    ? {OK, 8'd2, isa_version, store_available, fold_available, q_available, atx_available, byte_available, packet_available, autonomous_available, 1'b1, 32'd0}
                    : ((command == READ_RX || command == READ_RX_BURST) && status == OK)
                    ? {OK, 5'd0, read_count, rx_first, rx_second, rx_third, rx_fourth, 16'd0}
                    : (command == TIMED_RX_STATUS && status == OK)
                    ? {OK, 8'd1, timed_rx_flags, 40'd0}
                    : (command == READ_TIMED_RX && status == OK)
                    ? {OK, 8'd1, timed_rx_data, 40'd0}
                    : (command==TX_STATUS && status==OK)
                    ? {OK,8'd4,4'd0,atx_count==32,atx_busy,atx_owner,atx_configured,2'd0,atx_count,8'd32,5'd0,atx_pin,16'd0}
                    : {status, 56'b0};
    wire accept = request && status == OK;
    wire playing = store_available && accept && command == STORE_PLAY;
    wire starting = (accept && command == START) || playing;
    wire block_write = store_available && accept && store_block;
    wire serial_configuring = ENABLE_PACKED_SERIAL != 0 && accept && command == CONFIG_SERIAL;
    generate if (ENABLE_TIMED_RX) begin : independent_rx
        reg armed, idle_level, engine_owner;
        reg [2:0] pin_index, width_minus_one;
        reg [15:0] bit_ticks;
        assign timed_rx_pin=pin_index;
        wire [1:0] count;
        wire framing_error, overrun;
        wire reconfigure = accept && command == CONFIG_TIMED_RX;
        wire change_owner = autonomous_available && accept && command == CONFIG_TIMED_OWNER;
        wire disarm = accept && (command == STOP || command == CLEAR);
        assign timed_rx_flags = {2'b0, engine_owner, overrun, framing_error, armed, count};

        always @(posedge clk or negedge rst_n) begin
            if (!rst_n) begin
                armed <= 0;
                engine_owner <= 0;
                idle_level <= 0;
                pin_index <= 0;
                width_minus_one <= 0;
                bit_ticks <= 0;
            end else if (disarm) begin
                armed <= 0;
                engine_owner <= 0;
            end else if (change_owner) begin
                engine_owner <= payload[0];
            end else if (reconfigure) begin
                armed <= payload[0];
                pin_index <= payload[3:1];
                width_minus_one <= payload[6:4];
                idle_level <= payload[7];
                bit_ticks <= payload[23:8];
            end
        end

        timed_rx receiver (
            .clk(clk), .rst_n(rst_n), .enable(armed && !reconfigure && !change_owner && !disarm),
            .discard(packet_discard),
            .pin_sample(pins[pin_index]), .bit_ticks(bit_ticks),
            .width_minus_one(width_minus_one), .idle_level(idle_level),
            .take((accept && command == READ_TIMED_RX) || timed_take), .valid(timed_rx_valid),
            .data(timed_rx_data), .count(count), .framing_error(framing_error),
            .overrun(overrun)
        );
    end else begin : no_independent_rx
        assign timed_rx_pin=0;
        assign timed_rx_valid = 1'b0;
        assign timed_rx_data = 8'd0;
        assign timed_rx_flags = 8'd0;
    end endgenerate
    // Reset clears loading and word_count, which reject WRITE_WORD requests.
    // Memory contents are retained until overwritten by a new complete load.
    always @(posedge clk)
        if (accept && command == WRITE_WORD)
            memory[write_index[5:0]] <= payload[23:0];

    wire [23:0] word = memory[pc[5:0]];
    wire [3:0] opcode = word[23:20];
    wire fold = serial_enabled && fold_available && word[23:16] == 8'h94;
    wire [7:0] mask = word[15:8];
    wire [7:0] value = word[7:0];
    wire serial_transfer = serial_enabled && opcode == 14 && word[0];
    wire serial_branch = serial_enabled && opcode == 14 && word[2:0] == 3'b100;
    wire get_timed = serial_enabled && autonomous_available && opcode == 14 && word[3:0] == 4'h2;
    wire move_rx_tx = serial_enabled && autonomous_available && word == 24'he00006;
    // Packet operations use reserved even v2 extension words. Masks reject
    // every unused field; feature-off and v1 decode continue to reject them.
    wire packet_enabled = serial_enabled && packet_available;
    wire xor_rx_imm = packet_enabled && (word & 24'hff00ff) == 24'he0003a;
    wire branch_tx_rx = packet_enabled && (word & 24'hffc0ff) == 24'he0004a;
    wire receive_or = packet_enabled && (word & 24'hffc0bf) == 24'he0000e;
    wire discard_rx = packet_enabled && word == 24'he0001e;
    wire [6:0] packet_target = {1'b0, word[13:8]};
    wire packet_equal = tx_shift == rx_shift;
    wire packet_rx_error = timed_rx_flags[3] || timed_rx_flags[4];
    wire packet_last = delay_left == 1 || (delay_left == 0 && packet_timeout == 1);
    wire packet_rx_failed = packet_rx_error || (!timed_rx_valid && !word[6] && packet_last);
    wire [2:0] serial_clock_pin = word[19:17];
    wire [2:0] serial_tx_pin = word[16:14];
    wire [2:0] serial_rx_pin = word[13:11];
    wire serial_msb = word[7], serial_idle = word[6], serial_phase = word[5];
    wire serial_tx_on = word[4], serial_rx_on = word[3];
    wire serial_from_latch = word[2], serial_capture_only = word[1];
    wire byte_op = serial_enabled && byte_available && (word & 24'hf000ff)==24'he0005a;
    wire [3:0] byte_kind = word[19:16];
    wire [7:0] byte_arg = word[15:8];
    reg [4:0] byte_length, byte_remaining, byte_cursor, byte_valid;
    reg [15:0] byte_crc;
    reg [3:0] byte_crc_left;
    reg [5:0] byte_return;
    reg byte_return_valid;
    reg [7:0] byte_storage [0:15];
    wire byte_branch = (byte_kind==1 && rx_shift>16) ||
                       (byte_kind==2 && byte_remaining==0) ||
                       (byte_kind==6 && byte_cursor==byte_valid);
    reg byte_illegal;
    always @* begin
        case(byte_kind)
            1,2,6,13: byte_illegal=|byte_arg[7:6];
            9,12: byte_illegal=|byte_arg[7:1];
            10: byte_illegal=byte_arg>2;
            15: byte_illegal=0;
            default: byte_illegal=|byte_arg;
        endcase
    end
    wire [7:0] byte_feed = byte_kind==15 ? byte_arg :
                           byte_arg==0 ? rx_shift : byte_arg==1 ? {3'd0,byte_length} : tx_shift;
    wire q_primary=serial_enabled && q_available && (word&24'hf000ff)==24'he0007a;
    wire q_branch=serial_enabled && q_available && (word&24'hf000ff)==24'he0008a;
    wire q_instruction=q_primary || q_branch;
    wire q_pin_conflict=q_configured &&
       (((opcode==1 || opcode==2) && |(mask&q_owned)) ||
        (opcode==9 && !fold && q_owned[word[2:0]]) || serial_transfer);
    wire atx_escape=serial_enabled && atx_available && (word & 24'hf000ff)==24'he0006a;
    wire [3:0] atx_kind=word[19:16];
    wire atx_bad_word=atx_kind>3 || (atx_kind!=2 && word[15:8]!=0);
    wire atx_instruction_ready=atx_kind==3 ? atx_drain : atx_free!=0;
    wire atx_deadline=atx_timeout!=0 && (atx_wait==1 || (atx_wait==0 && atx_timeout==1));
    wire atx_pin_conflict=atx_configured &&
        (((opcode==1 || opcode==2) && |(mask & atx_mask)) ||
         (opcode==9 && !fold && word[2:0]==atx_pin) || opcode==8 ||
         (serial_transfer && (serial_clock_pin==atx_pin || (serial_tx_on && serial_tx_pin==atx_pin))));
    reg illegal;
    always @* begin
        case (opcode)
            0: illegal = |word[19:0];
            14: begin
                if(q_instruction)illegal=q_bad;
                else if (atx_escape) illegal=atx_bad_word;
                else if (byte_op) illegal=byte_illegal;
                else if (serial_transfer)
                    illegal = !(serial_tx_on || serial_rx_on)
                           || (serial_tx_on ? serial_tx_pin == serial_clock_pin
                                            : serial_tx_pin != 0 || serial_from_latch)
                           || (serial_rx_on ? serial_rx_pin == serial_clock_pin
                                            : serial_rx_pin != 0 || serial_capture_only)
                           || (serial_tx_on && serial_rx_on && serial_tx_pin == serial_rx_pin);
                else if (get_timed || move_rx_tx || xor_rx_imm || branch_tx_rx || receive_or || discard_rx)
                    illegal = 0;
                else if (serial_branch)
                    illegal = (|word[19:18]) || (word[17] && (|word[16:10]));
                else
                    illegal = |word[19:0];
            end
            1, 2: illegal = |word[19:16];
            3: illegal = (|word[19:16]) || word[15:0] == 0;
            6: illegal = (|word[19:8]) || value == 0;
            5, 7: illegal = |word[19:6];
            8, 11: illegal = |word[19:16];
            9: illegal = !fold && (|word[19:4]);
            10: illegal = |word[19:4];
            12: illegal = |word[19:8];
            4: illegal = 0;
            13: illegal = |word[19:10];
            15: illegal = (|word[19:8]) || value == 0;
            default: illegal = 1;
        endcase
    end

    wire [6:0] target = {1'b0, word[5:0]};
    wire [6:0] serial_target = {1'b0, word[8:3]};
    wire host_tx_push=accept && (command==WRITE_TX || command==WRITE_TX_BURST);
    wire push=host_tx_push && !atx_configured;
    // The SPI receiver right-aligns staged bytes. Align the oldest at the MSB.
    reg [31:0] tx_bytes;
    always @* begin
        case (write_count)
            3'd1: tx_bytes = {payload[7:0], 24'd0};
            3'd2: tx_bytes = {payload[15:0], 16'd0};
            3'd3: tx_bytes = {payload[23:0], 8'd0};
            default: tx_bytes = payload;
        endcase
    end
    wire tx_available = tx_count != 0 || push;
    wire last_check = delay_left == 1 || (delay_left == 0 && word[15:0] == 1);
    wire timed_last = delay_left == 1 || (delay_left == 0 && word[19:4] == 1);
    wire rx_pop = accept && (command == READ_RX || command == READ_RX_BURST);
    wire rx_space = rx_count < 4 || rx_pop;
    wire pin_match = pins[word[19:17]] == word[16];
    wire branch_taken = pins[word[9:7]] == word[6];
    wire serial_taken = (word[17] ? {7'd0, rx_parity} : rx_shift) == word[16:9];
    wire serial_fifo_tx = serial_tx_on && !serial_from_latch;
    wire serial_fifo_rx = serial_rx_on && !serial_capture_only;
    // A transfer reserves one slot before clocking. While it executes, no
    // other instruction can push RX and host commands can only drain it.
    wire serial_tx_blocked = serial_fifo_tx && !tx_available;
    wire serial_rx_blocked = serial_fifo_rx && !rx_space;
    wire serial_wait = serial_tx_blocked || serial_rx_blocked;
    wire serial_deadline = delay_left == 1 || (delay_left == 0 && serial_timeout == 1);
    wire serial_due = serial_active && serial_edges_left != 0 && delay_left == 1;
    wire serial_leading = !serial_edges_left[0];
    wire serial_sample_phase = serial_leading != serial_phase;
    wire serial_sample = serial_samples[1];
    wire serial_done = serial_active &&
                       ((serial_due && serial_edges_left == 1 && (!serial_phase || !serial_rx_on))
                        || (serial_edges_left == 0 && serial_sample));
    wire serial_pin_bit = pins[serial_rx_pin];
    wire [7:0] serial_sampled = serial_msb ? {serial_rx[6:0], serial_pin_bit}
                                          : {serial_pin_bit, serial_rx[7:1]};
    wire [7:0] serial_raw_rx = serial_sample ? serial_sampled : serial_rx;
    wire [7:0] serial_result = serial_msb ? serial_raw_rx : serial_raw_rx >> (3'd7 - word[10:8]);
    reg [7:0] exec_fault;
    always @* begin
        if (pc >= word_count) exec_fault = 2;                    // PC_RANGE
        else if (illegal || q_pin_conflict || atx_pin_conflict || (atx_escape && (!atx_configured || !atx_owner))) exec_fault = 1;                        // ILLEGAL_INSTRUCTION
        else if (q_branch && {1'b0,word[13:8]}>=word_count)exec_fault=2;
        else if(atx_escape && !atx_instruction_ready && atx_deadline) exec_fault=4;
        else if ((buffer_run && (opcode==8 || (byte_op && byte_kind==0))) ||
                 (stream_run && byte_op && (byte_kind==5 || byte_kind==6 || byte_kind==7)) ||
                 ((buffer_run || stream_run) && byte_op && byte_kind==4)) exec_fault=8'h95;
        else if (byte_op && byte_kind==0 && rx_shift>16) exec_fault=8'h94;
        else if (byte_op && byte_kind==3 && byte_remaining==0) exec_fault=8'h91;
        else if (byte_op && ((byte_kind==4 && (byte_valid>=byte_length || byte_valid>=16)) ||
                            (byte_kind==7 && byte_cursor>=byte_valid))) exec_fault=8'h90;
        else if (byte_op && byte_kind==13 && byte_return_valid) exec_fault=8'h92;
        else if (byte_op && byte_kind==14 && !byte_return_valid) exec_fault=8'h93;
        else if (byte_op && ((byte_branch && packet_target>=word_count) ||
                    (byte_kind==13 && (packet_target>=word_count || pc+7'd1>=word_count)) ||
                    (byte_kind==14 && {1'b0,byte_return}>=word_count))) exec_fault=2;
        else if (get_timed && (!timed_rx_flags[5] || !timed_rx_flags[2])) exec_fault = 1;
        else if ((receive_or || discard_rx) && (!timed_rx_flags[5] || !timed_rx_flags[2])) exec_fault = 1;
        else if (((branch_tx_rx && packet_equal) || (receive_or && packet_rx_failed))
                 && packet_target >= word_count) exec_fault = 2;
        else if (get_timed && timed_rx_flags[3]) exec_fault = 8'h81;
        else if (get_timed && timed_rx_flags[4]) exec_fault = 8'h82;
        else if (get_timed && !timed_rx_valid && timed_last) exec_fault = 5;
        else if (serial_branch && serial_target >= word_count) exec_fault = 2;
        else if (opcode == 7 && loop_count == 0) exec_fault = 6; // LOOP_UNDERFLOW
        else if ((opcode == 5 || (opcode == 13 && branch_taken) || (opcode == 7 && loop_count > 1)) && target >= word_count)
            exec_fault = 2;
        else if (opcode == 8 && !stream_run && !tx_available && last_check) exec_fault = 4; // TX_TIMEOUT
        else if (opcode == 4 && !pin_match && last_check) exec_fault = 3;
        else if (opcode == 11 && !rx_space && last_check) exec_fault = 5;
        else if (serial_transfer && !serial_active && serial_wait && serial_deadline)
            exec_fault = serial_tx_blocked ? 8'd4 : 8'd5;
        else if (opcode == 15) exec_fault = value;
        else exec_fault = 0;
    end
    wire stopping = accept && command == STOP;
    wire serial_admit = !serial_active && !serial_wait;
    wire execute = running && exec_fault == 0 && !stopping;
    generate if(ENABLE_QUEUED_TRANSFER!=0 && ENABLE_PACKED_SERIAL!=0)begin : with_queued
    queued_transfer #(.ENABLE(1)) queued (
      .clk(clk),.rst_n(rst_n),.running(running),
      .abort(stopping || (running && (exec_fault!=0 || opcode==0)) || (accept && command==CLEAR)),
      .start(starting),.execute(execute && q_instruction),
      .request(request),.command(command),.length(length),.payload(payload),.word(word),
      .tx_latch(tx_shift),.rx_latch(rx_shift),.pins(pins),.od_mask(od_mask),
      .uart_mask((atx_configured ? atx_mask:8'd0)|(timed_rx_flags[2] ? 8'b1<<timed_rx_pin:8'd0)),
      .uart_flags(timed_rx_flags),.raised(2'd0),.status(q_status),.response(q_response),
      .configured(q_configured),.owned_mask(q_owned),.drive_mask(q_drive),.drive_out(q_out),
      .bad_word(q_bad),.retire(q_retire),.read_latch(q_read),.read_data(q_data),
      .events(q_events),.pending_count(q_pending),.completed_count(q_completed),.busy(q_busy),.wait_count(q_wait),.last_reason(q_reason));
    end else begin : without_queued
      assign q_status=8'd1;assign q_response={8'd1,56'd0};assign q_configured=0;
      assign q_owned=0;assign q_drive=0;assign q_out=0;assign q_bad=0;assign q_retire=0;
      assign q_read=0;assign q_data=0;assign q_events=0;assign q_pending=0;assign q_completed=0;
      assign q_busy=0;assign q_wait=0;assign q_reason=0;
    end endgenerate
    assign timed_take = execute && (get_timed || (receive_or && !packet_rx_failed)) && timed_rx_valid;
    assign packet_discard = execute && discard_rx;
    wire pop = execute && ((opcode == 8 && tx_available)
                          || (serial_transfer && serial_admit && serial_fifo_tx));
    wire rx_push = execute && ((opcode == 11 && rx_space)
                              || (serial_transfer && serial_done && serial_fifo_rx));
    wire [7:0] next_tx = tx_count == 0 ? tx_bytes[31:24] : tx_fifo[tx_head];
    wire [7:0] serial_source = serial_from_latch ? tx_shift : next_tx;
    always @(posedge clk)
        if (rx_push) rx_fifo[rx_tail] <= serial_transfer ? serial_result : rx_shift;
    // Each physical slot has a single write port. Two-bit offsets wrap at 4.
    genvar slot;
    generate for (slot = 0; slot < 4; slot = slot + 1) begin : tx_write
        localparam [1:0] SLOT = slot;
        wire [1:0] offset = SLOT - tx_tail;
        always @(posedge clk)
            if (push && {1'b0, offset} < write_count)
                tx_fifo[slot] <= tx_bytes[{~offset, 3'b000} +: 8];
    end endgenerate

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            rx_head <= 0;
            rx_tail <= 0;
            rx_count <= 0;
            tx_head <= 0;
            tx_tail <= 0;
            tx_count <= 0;
        end else if ((accept && command == CLEAR) || serial_configuring) begin
            rx_head <= 0;
            rx_tail <= 0;
            rx_count <= 0;
            tx_head <= 0;
            tx_tail <= 0;
            tx_count <= 0;
        end else begin
            if (rx_push) rx_tail <= rx_tail + 1'b1;
            if (rx_pop) rx_head <= rx_head + read_count[1:0];
            rx_count <= rx_count + {2'b0, rx_push} - (rx_pop ? read_count : 3'd0);
            if (push) tx_tail <= tx_tail + write_count[1:0];
            if (pop) tx_head <= tx_head + 1'b1;
            tx_count <= tx_count + (push ? write_count : 3'd0) - {2'b0, pop};
        end
    end
    wire atx_abort=stopping || (running && (exec_fault!=0 || opcode==0)) ||
        (accept && (command==START || command==STORE_PLAY || command==CLEAR || command==TX_CONFIG_COMMIT || command==TX_DISABLE));
    // Valid enqueue encodings exclude unrelated priority-decoder faults.
    wire atx_enqueue=running && !stopping && pc<word_count &&
        atx_escape && atx_kind<3 && !atx_bad_word &&
        atx_configured && atx_owner && atx_free!=0;
    wire [7:0] atx_byte=atx_kind==2 ? word[15:8] : atx_kind==1 ? rx_shift : tx_shift;
    wire [2:0] atx_push_count=atx_configured && host_tx_push ? write_count : atx_enqueue ? 3'd1 : 3'd0;
    generate if(ENABLE_AUTONOMOUS_TX!=0 && ENABLE_PACKED_SERIAL!=0) begin : independent_tx
      autonomous_tx sender(.clk(clk),.rst_n(rst_n),.enable(atx_configured && running),.abort(atx_abort),
        .width(atx_width),.parity(atx_parity),.two_stop(atx_two_stop),.msb(atx_msb),.idle_level(atx_idle),
        .bit_ticks(atx_ticks),.gap(atx_gap),.push_count(atx_push_count),
        .push_bytes(host_tx_push ? tx_bytes : {atx_byte,24'd0}),.free_after_advance(atx_free),
        .count(atx_count),.busy(atx_busy),.drain_ready(atx_drain),.level(atx_level));
    end else begin : no_independent_tx
      assign atx_free=0;assign atx_count=0;assign atx_busy=0;assign atx_drain=1;assign atx_level=1;
    end endgenerate
    always @(posedge clk or negedge rst_n) begin
      if(!rst_n) begin
        atx_selected<=0;atx_owner<=0;atx_msb<=0;atx_idle<=1;atx_two_stop<=0;
        atx_pin<=0;atx_width<=8;atx_parity<=0;atx_stage<=0;atx_header<=0;atx_timing<=0;
        atx_ticks<=0;atx_gap<=0;atx_timeout<=0;atx_wait<=0;
      end else begin
        if(atx_abort) atx_wait<=0;
        else if(execute && atx_escape) begin
          if(atx_instruction_ready) atx_wait<=0;
          else if(atx_timeout!=0) atx_wait<=(atx_wait==0 ? atx_timeout : atx_wait)-1'b1;
        end
        if(accept) case(command)
          TX_CONFIG_HEAD: begin atx_header<=payload;atx_stage<=1;end
          TX_CONFIG_TIMING: begin atx_timing<=payload;atx_stage<=2;end
          TX_CONFIG_COMMIT: begin
            atx_selected<=1;atx_pin<=atx_header[18:16];atx_owner<=atx_header[19];
            atx_msb<=atx_header[20];atx_idle<=atx_header[21];atx_two_stop<=atx_header[22];
            atx_width<=atx_header[11:8];atx_parity<=atx_header[1:0];
            atx_ticks<=staged_ticks;atx_gap<=staged_gap;atx_timeout<={payload[7:0],payload[15:8]};atx_stage<=0;
          end
          TX_DISABLE: begin atx_selected<=0;atx_stage<=0;end
          STOP,CLEAR: atx_stage<=0;
          default: ;
        endcase
      end
    end
    // Upload validity is independent of the instruction counters and cursor.
    // No reset tree on the 128 payload flops. STOP aborts a partial upload.
    // Optional core input contract with protocol_spi: on acceptance payload
    // is b0:b1:b2:b3. On the next three clocks payload[31:8] is b1:b2:b3.
    // No new command can arrive in those three clocks, even with a lost ACK.
    wire draining = store_owner == UPLOAD && store_filled[1:0] != 0 && store_filled < store_size;
    wire serial_write = (block_write || draining) && !stopping &&
        !(accept && (command==CLEAR || command==STORE_BEGIN || command==BEGIN_LOAD || command==CONFIG_SERIAL));
    wire [7:0] lane = !store_filled[1] ? payload[31:24] :
                      store_filled[1:0]==2 ? payload[23:16] : payload[15:8];
    wire store_fault = running && !stopping && exec_fault != 0;
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            store_owner <= EMPTY;
            store_size <= 0;
            store_filled <= 0;
        end else if (store_fault || (stopping && store_owner == UPLOAD) ||
                     (accept && (command == CLEAR || command == BEGIN_LOAD || command == CONFIG_SERIAL))) begin
            store_owner <= EMPTY;
            store_size <= 0;
            store_filled <= 0;
        end else if (store_available) begin
            if (accept && command == STORE_BEGIN) begin
                store_owner <= UPLOAD;
                store_size <= payload[4:0];
                store_filled <= 0;
            end else if (serial_write)
                store_filled <= store_filled + 5'd1;
            else if (accept && command == STORE_COMMIT)
                store_owner <= READY;
            else if (playing)
                store_owner <= payload[7] ? STREAM_RUN : BUFFER_RUN;
            else if ((stopping || (running && opcode==0)) && (stream_run || buffer_run))
                store_owner <= READY;
        end
    end

    // B_STORE's canonical encoding excludes every unrelated instruction fault.
    // Keep its write admission parallel to the general priority fault decoder.
    wire byte_store_write = rst_n && running && !stopping && !store_claimed &&
        serial_enabled && byte_available && word==24'he4005a &&
        pc<word_count && byte_valid<byte_length && byte_valid<16;
    genvar byte_bank;
    generate for(byte_bank=0;byte_bank<16;byte_bank=byte_bank+1) begin : payload_bank
        localparam [3:0] INDEX=byte_bank;
        // Eight local write sinks per bank; payload storage has no bulk reset.
        always @(posedge clk)
            if (serial_write && store_filled[3:0] == INDEX)
                byte_storage[byte_bank] <= lane;
            else if(byte_store_write && byte_valid[3:0]==INDEX)
                byte_storage[byte_bank] <= rx_shift;
    end endgenerate
    wire byte_clear = stopping || (running && (exec_fault!=0 || opcode==0)) ||
        (accept && (command==START || command==CLEAR || command==CONFIG_SERIAL));
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            byte_length<=0; byte_remaining<=0; byte_cursor<=0; byte_valid<=0;
            byte_crc<=0; byte_crc_left<=0; byte_return<=0; byte_return_valid<=0;
        end else if (byte_clear || playing) begin
            byte_length <= playing ? store_size : 0;
            byte_remaining <= playing ? store_size : 0;
            byte_cursor <= 0;
            byte_valid <= playing ? store_size : 0;
            byte_crc<=0; byte_crc_left<=0; byte_return<=0; byte_return_valid<=0;
        end else if (execute && stream_run && opcode==8) begin
            byte_cursor <= (byte_cursor + 5'd1 == store_size) ? 0 : byte_cursor + 5'd1;
        end else if (execute && byte_op) begin
            case(byte_kind)
                0: begin
                    byte_length <= rx_shift[4:0];
                    byte_remaining <= rx_shift[4:0];
                    // COUNT_RX can count fields independently of cyclic playback.
                    if (!stream_run) begin
                        byte_cursor <= 0;
                        byte_valid <= 0;
                    end
                end
                3: byte_remaining<=byte_remaining-1'b1;
                4: byte_valid<=byte_valid+1'b1;
                5: byte_cursor<=0;
                7: byte_cursor<=byte_cursor+1'b1;
                9: byte_crc<=byte_arg[0] ? 16'hffff : 16'h0000;
                10,15: byte_crc<=byte_crc ^ {byte_feed,8'd0};
                11: begin
                    byte_crc<={byte_crc[14:0],1'b0} ^ (byte_crc[15] ? 16'h1021 : 16'h0000);
                    byte_crc_left<=byte_crc_left==0 ? 4'd7 : byte_crc_left-1'b1;
                end
                13: begin byte_return<=pc[5:0]+6'd1;byte_return_valid<=1;end
                14: byte_return_valid<=0;
                default: ;
            endcase
        end
    end
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            running <= 0;
            fault_code <= 0;
            loop_count <= 0;
            rx_shift <= 0;
            tx_shift <= 0;
            loading <= 0;
            valid <= 0;
            pc <= 0;
            word_count <= 0;
            write_index <= 0;
            delay_left <= 0;
            out_latch <= 0;
            oe_latch <= 0;
            od_mask <= 0;
            serial_selected <= 0;
            serial_half_period <= 0;
            serial_timeout <= 0;
            packet_timeout <= 16'd3000;
            serial_active <= 0;
            serial_edges_left <= 0;
            serial_samples <= 0;
            serial_tx <= 0;
            serial_rx <= 0;
            rx_parity <= 0;
        end else if (stopping || (running && (exec_fault != 0 || opcode == 0))) begin
            running <= 0;
            out_latch <= 0;
            oe_latch <= 0;
            delay_left <= 0;
            serial_active <= 0;
            serial_samples <= 0;
            if (!stopping) fault_code <= exec_fault;
        end else if (running) begin
            case (opcode)
                1: begin
                    out_latch <= (out_latch & ~mask) | (value & mask);
                    pc <= pc + 1'b1;
                end
                2: begin
                    oe_latch <= (oe_latch & ~mask) | (value & mask);
                    pc <= pc + 1'b1;
                end
                3: begin
                    if (delay_left == 0) delay_left <= word[15:0] - 1'b1;
                    else delay_left <= delay_left - 1'b1;
                    if (last_check)
                        pc <= pc + 1'b1;
                end
                5: pc <= target; // JMP
                6: begin // LOOP
                    loop_count <= value;
                    pc <= pc + 1'b1;
                end
                7: begin // DJNZ
                    loop_count <= loop_count - 1'b1;
                    pc <= loop_count == 1 ? pc + 1'b1 : target;
                end
                4, 8, 11: begin // WAIT, GET_TX and PUT_RX share a timeout counter.
                    if ((opcode == 4 && pin_match) || (opcode == 8 && (stream_run || tx_available)) ||
                        (opcode == 11 && rx_space)) begin
                        if (opcode == 8)
                            tx_shift <= stream_run ? byte_storage[byte_cursor[3:0]] : next_tx;
                        delay_left <= 0;
                        pc <= pc + 1'b1;
                    end else if (word[15:0] != 0) begin
                        delay_left <= (delay_left == 0 ? word[15:0] : delay_left) - 1'b1;
                    end
                end
                9: if (fold) begin
                    // Consume once on issue. delay_left counts extra clocks only.
                    if (delay_left == 0) begin
                        rx_shift <= {rx_shift[6:0], tx_shift[7]};
                        tx_shift <= {tx_shift[6:0], 1'b0};
                        if (tx_shift[7] && word[15:0] != 0)
                            delay_left <= word[15:0];
                        else
                            pc <= pc + 1'b1;
                    end else begin
                        delay_left <= delay_left - 1'b1;
                        if (delay_left == 1) pc <= pc + 1'b1;
                    end
                end else begin // TXBIT, direction in bit 3
                    out_latch[word[2:0]] <= word[3] ? tx_shift[7] : tx_shift[0];
                    tx_shift <= word[3] ? {tx_shift[6:0], 1'b0} : {1'b0, tx_shift[7:1]};
                    pc <= pc + 1'b1;
                end
                10: begin // RXBIT
                    rx_shift <= word[3] ? {rx_shift[6:0], pins[word[2:0]]}
                                        : {pins[word[2:0]], rx_shift[7:1]};
                    pc <= pc + 1'b1;
                end
                13: pc <= branch_taken ? target : pc + 1'b1;
                14: begin
                    if(q_instruction)begin
                        if(q_branch)pc<=|(q_events&word[19:14]) ? {1'b0,word[13:8]}:pc+1'b1;
                        else if(q_retire)begin pc<=pc+1'b1;if(q_read)rx_shift<=q_data;end
                    end else if(atx_escape) begin
                        if(atx_instruction_ready) pc<=pc+1'b1;
                    end else if (byte_op) begin
                        pc<=pc+1'b1;
                        case(byte_kind)
                            1,2,6: if (byte_branch) pc<=packet_target;
                            7: rx_shift<=byte_storage[byte_cursor[3:0]];
                            8: tx_shift<={3'd0,byte_length};
                            11: if (byte_crc_left!=1) pc<=pc;
                            12: tx_shift<=byte_arg[0] ? byte_crc[7:0] : byte_crc[15:8];
                            13: pc<=packet_target;
                            14: pc<={1'b0,byte_return};
                            default: ;
                        endcase
                    end else if (xor_rx_imm) begin
                        rx_shift <= rx_shift ^ word[15:8];
                        pc <= pc + 1'b1;
                    end else if (branch_tx_rx) begin
                        pc <= packet_equal ? packet_target : pc + 1'b1;
                    end else if (discard_rx) begin
                        delay_left <= 0;
                        pc <= pc + 1'b1;
                    end else if (receive_or) begin
                        if (packet_rx_failed) begin
                            // Preserve the queue/error until an explicit discard.
                            delay_left <= 0;
                            pc <= packet_target;
                        end else if (timed_rx_valid) begin
                            rx_shift <= timed_rx_data;
                            delay_left <= 0;
                            pc <= pc + 1'b1;
                        end else if (!word[6]) begin
                            delay_left <= (delay_left == 0 ? packet_timeout : delay_left) - 1'b1;
                        end
                    end else if (get_timed) begin
                        if (timed_rx_valid) begin
                            rx_shift <= timed_rx_data;
                            delay_left <= 0;
                            pc <= pc + 1'b1;
                        end else if (word[19:4] != 0) begin
                            delay_left <= (delay_left == 0 ? word[19:4] : delay_left) - 1'b1;
                        end
                    end else if (move_rx_tx) begin
                        tx_shift <= rx_shift;
                        pc <= pc + 1'b1;
                    end else if (serial_transfer) begin
                        if (!serial_active) begin
                            if (serial_wait) begin
                                delay_left <= (delay_left == 0 ? serial_timeout : delay_left) - 1'b1;
                            end else begin
                                serial_active <= 1;
                                serial_edges_left <= {1'b0, word[10:8], 1'b0} + 5'd2;
                                serial_samples <= 0;
                                serial_rx <= 0;
                                delay_left <= serial_half_period;
                                out_latch[serial_clock_pin] <= serial_idle;
                                serial_tx <= serial_source;
                                if (serial_tx_on && !serial_phase) begin
                                    out_latch[serial_tx_pin] <= serial_msb ? serial_source[7] : serial_source[0];
                                    serial_tx <= serial_msb ? {serial_source[6:0], 1'b0}
                                                            : {1'b0, serial_source[7:1]};
                                end
                            end
                        end else begin
                            // Sample the synchronized value from the actual
                            // generated edge, two system clocks later.
                            serial_samples <= {serial_samples[0], serial_due && serial_sample_phase && serial_rx_on};
                            if (serial_sample) serial_rx <= serial_sampled;
                            if (serial_due) begin
                                out_latch[serial_clock_pin] <= serial_idle ^ serial_leading;
                                serial_edges_left <= serial_edges_left - 1'b1;
                                delay_left <= serial_half_period;
                                if (serial_tx_on && !serial_sample_phase && serial_edges_left != 1) begin
                                    out_latch[serial_tx_pin] <= serial_msb ? serial_tx[7] : serial_tx[0];
                                    serial_tx <= serial_msb ? {serial_tx[6:0], 1'b0} : {1'b0, serial_tx[7:1]};
                                end
                            end else if (serial_edges_left != 0) begin
                                delay_left <= delay_left - 1'b1;
                            end
                            if (serial_done) begin
                                serial_active <= 0;
                                delay_left <= 0;
                                if (serial_rx_on) begin
                                    rx_shift <= serial_result;
                                    rx_parity <= rx_parity ^ (^serial_result);
                                end
                                pc <= pc + 1'b1;
                            end
                        end
                    end else if (serial_branch) begin
                        pc <= serial_taken ? serial_target : pc + 1'b1;
                    end else begin
                        rx_shift <= 0;
                        rx_parity <= 0;
                        pc <= pc + 1'b1;
                    end
                end
                12: begin // LOAD_TX
                    tx_shift <= value;
                    pc <= pc + 1'b1;
                end
                default: ;
            endcase
        end else if (accept) begin
            case (command)
                BEGIN_LOAD: begin
                    valid <= 0;
                    loading <= 1;
                    word_count <= payload[6:0];
                    write_index <= 0;
                end
                WRITE_WORD: write_index <= write_index + 1'b1;
                COMMIT_LOAD: begin
                    valid <= 1;
                    loading <= 0;
                end
                CONFIG_OD: od_mask <= payload[7:0];
                CONFIG_PACKET_TIMEOUT: packet_timeout <= payload[15:0];
                CONFIG_SERIAL: begin
                    // Changing decoders or timing invalidates even a partial
                    // load. Keep a prior fault latched until the host clears it.
                    serial_selected <= 1;
                    serial_half_period <= payload[31:16];
                    serial_timeout <= payload[15:0];
                    valid <= 0;
                    loading <= 0;
                    word_count <= 0;
                    write_index <= 0;
                    pc <= 0;
                    loop_count <= 0;
                    tx_shift <= 0;
                    rx_shift <= 0;
                    rx_parity <= 0;
                end
                START, STORE_PLAY: begin
                    loop_count <= 0;
                    rx_parity <= 0;
                    rx_shift <= 0;
                    tx_shift <= 0;
                    pc <= 0;
                    running <= 1;
                end
                CLEAR: begin
                    loop_count <= 0;
                    rx_parity <= 0;
                    rx_shift <= 0;
                    tx_shift <= 0;
                    pc <= 0;
                    fault_code <= 0;
                    write_index <= 0;
                    loading <= 0;
                end
                default: ;
            endcase
        end
    end
endmodule
