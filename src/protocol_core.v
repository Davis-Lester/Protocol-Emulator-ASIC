`default_nettype none

module protocol_core (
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
               WRITE_TX_BURST = 8'h0a, READ_RX_BURST = 8'h0b;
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
    assign tx_ready = tx_count < 4;
    assign fault = |fault_code;
    reg [15:0] delay_left;
    reg [7:0] out_latch, oe_latch, od_mask;
    assign pin_out = out_latch & ~od_mask;
    assign pin_oe = oe_latch & ~(out_latch & od_mask);

    wire [2:0] write_count = command == WRITE_TX ? 3'd1 : length[2:0];
    wire [2:0] read_count = command == READ_RX ? 3'd1 : payload[2:0];
    wire [2:0] tx_free = 3'd4 - tx_count;
    reg [7:0] status;
    always @* begin
        status = OK;
        case (command)
            STATUS, STOP: if (length != 0) status = BAD_LENGTH;
            START, CLEAR, COMMIT_LOAD: begin
                if (length != 0) status = BAD_LENGTH;
                else if (running) status = BAD_STATE;
                else if (command == START && (!valid || fault)) status = BAD_STATE;
                else if (command == COMMIT_LOAD && (!loading || write_index != word_count))
                    status = BAD_STATE;
            end
            BEGIN_LOAD, CONFIG_OD: begin
                if (length != 1) status = BAD_LENGTH;
                else if (running) status = BAD_STATE;
                else if (command == BEGIN_LOAD && (payload[7:0] == 0 || payload[7:0] > 64))
                    status = BAD_COUNT;
            end
            WRITE_WORD: begin
                if (length != 3) status = BAD_LENGTH;
                else if (running || !loading || write_index >= word_count) status = BAD_STATE;
            end
            WRITE_TX: begin
                if (length != 1) status = BAD_LENGTH;
                else if (!tx_ready) status = FIFO_FULL;
            end
            READ_RX: begin
                if (length != 0) status = BAD_LENGTH;
                else if (!rx_valid) status = FIFO_EMPTY;
            end
            WRITE_TX_BURST: begin
                if (length == 0 || length > 4) status = BAD_LENGTH;
                else if (write_count > tx_free) status = FIFO_FULL;
            end
            READ_RX_BURST: begin
                if (length != 1) status = BAD_LENGTH;
                else if (payload[7:0] == 0 || payload[7:0] > 4) status = BAD_COUNT;
                else if (read_count > rx_count) status = FIFO_EMPTY;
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
    assign response = (command == STATUS && status == OK)
                    ? {OK, 8'd6, 8'd1, flags, fault_code, 1'b0, pc,
                       5'b0, tx_count, 5'b0, rx_count}
                    : ((command == READ_RX || command == READ_RX_BURST) && status == OK)
                    ? {OK, 5'd0, read_count, rx_first, rx_second, rx_third, rx_fourth, 16'd0}
                    : {status, 56'b0};
    wire accept = request && status == OK;
    // Reset clears loading and word_count, which reject WRITE_WORD requests.
    // Memory contents are retained until overwritten by a new complete load.
    always @(posedge clk)
        if (accept && command == WRITE_WORD)
            memory[write_index[5:0]] <= payload[23:0];

    wire [23:0] word = memory[pc[5:0]];
    wire [3:0] opcode = word[23:20];
    wire [7:0] mask = word[15:8];
    wire [7:0] value = word[7:0];
    reg illegal;
    always @* begin
        case (opcode)
            0, 14: illegal = |word[19:0];
            1, 2: illegal = |word[19:16];
            3: illegal = (|word[19:16]) || word[15:0] == 0;
            6: illegal = (|word[19:8]) || value == 0;
            5, 7: illegal = |word[19:6];
            8, 11: illegal = |word[19:16];
            9, 10: illegal = |word[19:4];
            12: illegal = |word[19:8];
            4: illegal = 0;
            13: illegal = |word[19:10];
            15: illegal = (|word[19:8]) || value == 0;
            default: illegal = 1;
        endcase
    end

    wire [6:0] target = {1'b0, word[5:0]};
    wire push = accept && (command == WRITE_TX || command == WRITE_TX_BURST);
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
    wire rx_pop = accept && (command == READ_RX || command == READ_RX_BURST);
    wire rx_space = rx_count < 4 || rx_pop;
    wire pin_match = pins[word[19:17]] == word[16];
    wire branch_taken = pins[word[9:7]] == word[6];
    reg [7:0] exec_fault;
    always @* begin
        if (pc >= word_count) exec_fault = 2;                    // PC_RANGE
        else if (illegal) exec_fault = 1;                        // ILLEGAL_INSTRUCTION
        else if (opcode == 7 && loop_count == 0) exec_fault = 6; // LOOP_UNDERFLOW
        else if ((opcode == 5 || (opcode == 13 && branch_taken) || (opcode == 7 && loop_count > 1)) && target >= word_count)
            exec_fault = 2;
        else if (opcode == 8 && !tx_available && last_check) exec_fault = 4; // TX_TIMEOUT
        else if (opcode == 4 && !pin_match && last_check) exec_fault = 3;
        else if (opcode == 11 && !rx_space && last_check) exec_fault = 5;
        else if (opcode == 15) exec_fault = value;
        else exec_fault = 0;
    end
    wire stopping = accept && command == STOP;
    wire pop = running && opcode == 8 && exec_fault == 0 && !stopping && tx_available;
    wire rx_push = running && opcode == 11 && exec_fault == 0 && !stopping && rx_space;
    always @(posedge clk)
        if (rx_push) rx_fifo[rx_tail] <= rx_shift;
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
        end else if (accept && command == CLEAR) begin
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
        end else if (stopping || (running && (exec_fault != 0 || opcode == 0))) begin
            running <= 0;
            out_latch <= 0;
            oe_latch <= 0;
            delay_left <= 0;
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
                    if ((opcode == 4 && pin_match) || (opcode == 8 && tx_available) ||
                        (opcode == 11 && rx_space)) begin
                        if (opcode == 8)
                            tx_shift <= tx_count == 0 ? tx_bytes[31:24] : tx_fifo[tx_head];
                        delay_left <= 0;
                        pc <= pc + 1'b1;
                    end else if (word[15:0] != 0) begin
                        delay_left <= (delay_left == 0 ? word[15:0] : delay_left) - 1'b1;
                    end
                end
                9: begin // TXBIT, direction in bit 3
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
                    rx_shift <= 0;
                    pc <= pc + 1'b1;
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
                START: begin
                    loop_count <= 0;
                    rx_shift <= 0;
                    tx_shift <= 0;
                    pc <= 0;
                    running <= 1;
                end
                CLEAR: begin
                    loop_count <= 0;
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
