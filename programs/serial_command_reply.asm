; P0 selects the peer, P3 is the clock, P2 is input and P1 is output.
; Receive a four-bit MSB-first header. Reply locally or reject with a trap.
    OUT 0x0b, 1
    OE 0x0b, 0x0b
    OUT 1, 0
    SERIAL P3, -, P2, 4, MSB, 0, FIFO, CAPTURE
    BRRX 0xa, alpha
    BRRX 0x5, beta
    OUT 1, 1
    TRAP 0x31
alpha:
    LOAD_TX 0x96
    JMP reply
beta:
    LOAD_TX 0x69
reply:
    SERIAL P3, P1, -, 8, MSB, 0, LATCH, FIFO
    DELAY 8
    OUT 1, 1
    HALT
