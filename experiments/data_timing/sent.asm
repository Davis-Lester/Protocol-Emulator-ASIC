; Reuse the full 24-bit FIFO + CRC4 contract. P0 only.
frame:
OUT 1,1
OE 1,1
DELAY 2844
GET_TX 0
CLEAR_RX
XOR_RX_IMM 5
LOOP 3
OUT 1,0
DELAY 749
OUT 1,1
DELAY 7649
OUT 1,0
DELAY 749
OUT 1,1
DELAY 1048
pair:
CALL symbol
DELAY 40
CALL symbol
DJNZ more
LOOP 4
augment:
; TX shifted out, hence zero contribution to weighted delay.
CALL bitzero
DJNZ augment
MOV_RX_TX
LOOP 4
align:
BITTIME MSB,SHIFT,0
DJNZ align
CALL symbol
DELAY 41
OUT 1,0
DELAY 748
JMP frame
more:
GET_TX 1
DELAY 37
JMP pair
symbol:
OUT 1,0
DELAY 749
OUT 1,1
DELAY 991
BITTIME MSB,FOLD,1200
BR_RX_GT_CAP pad3
BRRX 16,reduce3
JMP next3
pad3:
DELAY 1
reduce3:
XOR_RX_IMM 29
next3:
BITTIME MSB,FOLD,600
BR_RX_GT_CAP pad2
BRRX 16,reduce2
JMP next2
pad2:
DELAY 1
reduce2:
XOR_RX_IMM 29
next2:
BITTIME MSB,FOLD,300
BR_RX_GT_CAP pad1
BRRX 16,reduce1
JMP next1
pad1:
DELAY 1
reduce1:
XOR_RX_IMM 29
next1:
bitzero:
BITTIME MSB,FOLD,150
BR_RX_GT_CAP pad0
BRRX 16,reduce0
JMP next0
pad0:
DELAY 1
reduce0:
XOR_RX_IMM 29
next0:
RET
