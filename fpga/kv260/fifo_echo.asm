; KV260 fixture loops P1 back to its own input.
    OE 2,2
byte:
    GET_TX 0
    LOOP 8
bit:
    TXBIT P1,MSB
    DELAY 2
    RXBIT P1,MSB
    DJNZ bit
    PUT_RX 0
    JMP byte
