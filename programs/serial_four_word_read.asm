; Read four words. The peer sends an 8-bit ready header and four 9-bit words.
; Each word's ninth bit is even parity over the eight data bits.
    OUT 0x09, 1
    OE 0x09, 0x09
    OUT 1, 0
    SERIAL P3, -, P2, 8, MSB, 0, FIFO, CAPTURE
    BRRX 0xc3, ready
    OUT 1, 1
    TRAP 0x31
ready:
    LOOP 4
word:
    CLEAR_RX
    SERIAL P3, -, P2, 8, MSB, 0, FIFO, FIFO
    SERIAL P3, -, P2, 1, MSB, 0, FIFO, CAPTURE
    BRPARITY 1, corrupt
    DJNZ word
    OUT 1, 1
    HALT
corrupt:
    OUT 1, 1
    TRAP 0x32
