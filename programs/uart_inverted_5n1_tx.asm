; Transmit five inverted data bits, LSB first, at 6400 clocks per bit.
; The host complements each payload byte before writing the TX FIFO.
    OUT     0x02, 0x00
    OE      0x02, 0x02
    DELAY   6399
next_byte:
    GET_TX  0
    LOOP    5
    OUT     0x02, 0x02
    DELAY   6399
data_bit:
    TXBIT   P1, LSB
    DELAY   6398
    DJNZ    data_bit
    OUT     0x02, 0x00
    DELAY   6396
    JMP     next_byte
