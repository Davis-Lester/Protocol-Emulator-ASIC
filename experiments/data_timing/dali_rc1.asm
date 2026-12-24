; P0 DALI logical line. FIFO contains inverted address and inverted data.
OUT 1,1
OE 1,1
OUT 1,0
DELAY 20832
OUT 1,1
DELAY 20829
CALL octet
CALL octet
OUT 1,1
DELAY 41666
DELAY 41666
HALT
octet:
GET_TX 1
LOOP 8
bit:
TXBIT P0,MSB
DELAY 20831
BRPIN P0,1,high
OUT 1,1
JMP next
high:
OUT 1,0
DELAY 1
next:
DELAY 20830
DJNZ bit
RET
