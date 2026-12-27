; PLAY starts with RX = CRC = 0 and remaining = stored byte count.
scan:
GET_TX 1
CRC_FEED 2
CRC_STEP
COUNT_DEC
BR_COUNT_ZERO high
JMP scan
high:
CRC_TX 0
BR_TX_RX lowbyte
; On mismatch RX is zero, so this path reaches RET with no return address.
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
finish:
DELAY 56
CALL low
GET_TX 1
frame:
OUT 1,1
OE 1,1
CLEAR_RX
XOR_RX_IMM 3
COUNT_RX
XOR_RX_IMM 6
DELAY 2840
CALL low
DELAY 7647
CALL low
DELAY 995
nextbyte:
GET_TX 1
LOOP 2
DELAY 49
JMP symbol
second:
DELAY 55
symbol:
CALL low
DELAY 966
FOLD 1200
CALL reduce
FOLD 600
CALL reduce
FOLD 300
CALL reduce
FOLD 150
CALL reduce
BR_COUNT_ZERO finish
DJNZ second
COUNT_DEC
BR_COUNT_ZERO augment
JMP nextbyte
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
low:
OUT 1,0
DELAY 749
OUT 1,1
RET
lowbyte:
CRC_TX 1
BR_TX_RX frame
; Low mismatch falls off PC 63 to PC_RANGE with OE still off.
