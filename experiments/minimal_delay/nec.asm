; FIFO contains bit-reversed bytes for address, complement, command, complement.
OE 1,1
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
DELAY 28124
OUT 1,0
FOLD 56249
DELAY 28122
DJNZ bit
RET
