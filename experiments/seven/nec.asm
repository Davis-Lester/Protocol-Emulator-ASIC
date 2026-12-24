; P0 active high NEC envelope, P1 scratch output with pad readback.
; FIFO contains address, complement, command, complement.
OE 3,3
OUT 1,1
LOOP 9
lead:
DELAY 49998
DJNZ lead
DELAY 8
OUT 1,0
LOOP 5
space:
DELAY 44998
DJNZ space
DELAY 1
CALL octet
CALL octet
CALL octet
CALL octet
OUT 1,1
DELAY 28124
OUT 1,0
DELAY 50000
HALT
octet:
GET_TX 1
LOOP 8
bit:
OUT 1,1
TXBIT P1,LSB
DELAY 28123
OUT 1,0
BRPIN P1,1,long
DELAY 28121
JMP next
long:
DELAY 56250
DELAY 28121
next:
DJNZ bit
RET
