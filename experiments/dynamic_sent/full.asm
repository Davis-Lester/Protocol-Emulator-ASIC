; Full 24-bit SENT fast channel. P0 waveform, P1 shift, P2 phase, P3 CRC flag.
; Read back driven pads. Queue three MSB-first bytes per sample.
frame:
OUT 13,5
OE 15,15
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
DELAY 1049
symbol:
OUT 1,0
DELAY 749
OUT 1,1
DELAY 953
CALL step
BRPIN P1,0,b2
DELAY 1200
b2:
CALL step
BRPIN P1,0,b1
DELAY 600
b1:
CALL step
BRPIN P1,0,b0
DELAY 300
b0:
CALL step
BRPIN P1,0,tail
DELAY 150
tail:
BRPIN P3,1,finish
BRPIN P2,0,pair
OUT 4,0
DELAY 52
JMP symbol
pair:
DJNZ more
LOOP 4
; Shift in four zeros, then align the remainder to TX[7:4].
augment:
CALL step
DJNZ augment
MOV_RX_TX
LOOP 4
align:
TXBIT P1,MSB
DJNZ align
OUT 8,8
JMP symbol
more:
GET_TX 1
OUT 4,4
DELAY 50
JMP symbol
finish:
DELAY 55
OUT 1,0
DELAY 748
JMP frame
; Pin feedback settles before the shift. Both reduction branches and
; the no-reduction path take three clocks after RXBIT.
step:
TXBIT P1,MSB
DELAY 2
RXBIT P1,MSB
BR_RX_GT_CAP reduce
BRRX 16,xor
JMP return
reduce:
DELAY 1
xor:
XOR_RX_IMM 29
return:
RET
