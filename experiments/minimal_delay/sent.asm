; Full 24-bit stream, P0 only. Count bytes independently of the nibble loop.
frame:
OUT 1,1
OE 1,1
CLEAR_RX
XOR_RX_IMM 3
COUNT_RX
XOR_RX_IMM 6
DELAY 2840
GET_TX 0
LOOP 2
DELAY 2
OUT 1,0
DELAY 749
OUT 1,1
DELAY 7649
OUT 1,0
DELAY 749
OUT 1,1
DELAY 994
second:
DELAY 55
symbol:
OUT 1,0
DELAY 749
OUT 1,1
DELAY 968
FOLD 1200
CALL reduce
FOLD 600
CALL reduce
FOLD 300
CALL reduce
FOLD 150
CALL reduce
; Clock 1743 plus the data-dependent component
BR_COUNT_ZERO finish
DJNZ second
COUNT_DEC
BR_COUNT_ZERO augment
GET_TX 1
LOOP 2
DELAY 50
JMP symbol
augment:
LOOP 4
zero:
FOLD 0
CALL reduce
DJNZ zero
MOV_RX_TX
LOOP 4
align:
FOLD 0
DJNZ align
DELAY 13
JMP symbol
finish:
DELAY 56
OUT 1,0
DELAY 748
JMP frame
; All routes take four clocks including RET.
reduce:
BR_RX_GT_CAP pad
BRRX 16,xor
JMP done
pad:
DELAY 1
xor:
XOR_RX_IMM 29
done:
RET
