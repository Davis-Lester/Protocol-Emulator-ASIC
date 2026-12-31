; P6 strobe. Peer owns P4/P0 until the final fall.
frame:
CLEAR_RX
LOOP 4
pair:
BRPIN 6,0,pair
RXBIT 4,1
RXBIT 0,1
high:
BRPIN 6,1,high
DJNZ pair
BRRX 212,a
BRRX 155,b
BRRX 188,c
JMP frame
a:
OUT 17,1
DELAY 14
OE 17,17
DELAY 16
OUT 17,16
JMP finish
b:
OUT 17,16
DELAY 14
OE 17,17
DELAY 16
OUT 17,1
JMP finish
c:
OUT 17,17
DELAY 14
OE 17,17
DELAY 16
OUT 17,0
JMP finish
finish:
DELAY 33
OE 17,0
JMP frame
