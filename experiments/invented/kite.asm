; P7. PLAY with a length-prefixed storage reservation.
OE 128,128
frame:
GET_TX 1
CALL digits
MOV_RX_TX
OUT 128,128
FOLD 16
DELAY 96
OUT 128,0
; Rebuild the byte after using its MSB for the delimiter.
LOOP 7
restore:
FOLD 0
DJNZ restore
XOR_RX_IMM 235
MOV_RX_TX
CALL digits
COUNT_DEC
BR_COUNT_ZERO done
DELAY 80
JMP frame
done:
HALT
digits:
LOOP 4
digit:
OUT 128,128
FOLD 32
FOLD 16
DELAY 22
OUT 128,0
DELAY 12
DJNZ digit
RET
