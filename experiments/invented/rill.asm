; P1 strobe, P5 challenge, P3 response.
OE 8,8
fresh:
CLEAR_RX
seek:
BRPIN 1,0,seek
RXBIT 5,1
LOOP 34
high1:
BRPIN 1,0,down1
DJNZ high1
JMP stuck
down1:
LOOP 34
low1:
BRPIN 1,1,up1
DJNZ low1
JMP fresh
up1:
RXBIT 5,1
LOOP 34
high2:
BRPIN 1,0,down2
DJNZ high2
JMP stuck
down2:
LOOP 34
low2:
BRPIN 1,1,up2
DJNZ low2
JMP fresh
up2:
RXBIT 5,1
LOOP 34
high3:
BRPIN 1,0,down3
DJNZ high3
JMP stuck
down3:
; Align the challenge to bits 7..5. Lower five bits never leave the chip.
RXBIT 5,1
RXBIT 5,1
RXBIT 5,1
RXBIT 5,1
RXBIT 5,1
XOR_RX_IMM 82
MOV_RX_TX
LOOP 3
reply:
OUT 8,8
FOLD 19
DELAY 28
OUT 8,0
DELAY 12
DJNZ reply
JMP fresh
stuck:
BRPIN 1,1,stuck
JMP fresh
