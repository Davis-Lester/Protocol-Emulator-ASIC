; Alternative direct DPIDR image for the program-space study.
    OUT 12, 4
    OE 12, 12
    LOAD_TX 255
    LOOP 7
reset_clocks:
    SERIAL P3, P2, -, 8, LSB, 0, LATCH, FIFO
    DJNZ reset_clocks
    LOAD_TX 0
    SERIAL P3, P2, -, 2, LSB, 0, LATCH, FIFO
    LOAD_TX 165
    SERIAL P3, P2, -, 8, LSB, 0, LATCH, FIFO
    OE 4, 0
    SERIAL P3, -, P2, 1, LSB, 0, FIFO, CAPTURE
    SERIAL P3, -, P2, 3, LSB, 0, FIFO, CAPTURE
    BRRX 1, data
    BRRX 2, short_ack
    BRRX 4, short_ack
    LOOP 4
discard:
    SERIAL P3, -, P2, 8, LSB, 0, FIFO, CAPTURE
    DJNZ discard
    SERIAL P3, -, P2, 1, LSB, 0, FIFO, CAPTURE
    SERIAL P3, -, P2, 1, LSB, 0, FIFO, CAPTURE
    OUT 4, 0
    OE 4, 4
    LOAD_TX 0
    SERIAL P3, P2, -, 8, LSB, 0, LATCH, FIFO
    TRAP 0x23

data:
    CLEAR_RX
    LOOP 4
read_byte:
    SERIAL P3, -, P2, 8, LSB, 0, FIFO, FIFO
    DJNZ read_byte
    SERIAL P3, -, P2, 1, LSB, 0, FIFO, CAPTURE
    ; Clock turnaround with P2 released and preserve the captured parity.
    SERIAL P3, P2, -, 1, LSB, 0, LATCH, FIFO
    OUT 4, 0
    OE 4, 4
    LOAD_TX 0
    SERIAL P3, P2, -, 8, LSB, 0, LATCH, FIFO
    BRPARITY 1, bad_parity
    HALT
bad_parity:
    TRAP 0x25

short_ack:
    ; Clock turnaround with P2 released and preserve the captured ACK.
    SERIAL P3, P2, -, 1, LSB, 0, LATCH, FIFO
    OUT 4, 0
    OE 4, 4
    LOAD_TX 0
    SERIAL P3, P2, -, 8, LSB, 0, LATCH, FIFO
    BRRX 2, wait
    TRAP 0x24
wait:
    TRAP 0x22
