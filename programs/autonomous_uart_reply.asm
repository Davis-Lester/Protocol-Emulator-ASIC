; ISA v2 with autonomous timed RX capability. Configure P2 RX externally.
    OUT 2,2
    OE 2,2
receive:
    GET_TIMED_RX 0
    BRRX 0xA5, echo
    LOAD_TX 0xEE
    JMP transmit
echo:
    MOV_RX_TX
transmit:
    LOOP 8
    OUT 2,0
    DELAY 173
bit:
    TXBIT P1,LSB
    DELAY 172
    DJNZ bit
    OUT 2,2
    DELAY 171
    JMP receive
