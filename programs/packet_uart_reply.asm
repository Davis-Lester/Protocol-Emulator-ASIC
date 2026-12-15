; Packet extension, v2. P2 RX / P1 TX, 174 cycles per bit.
; Configure packet timeout to 3000, timed RX engine ownership, then START.
; A5 01 payload (01 XOR payload) -> payload (01 XOR payload).
OUT 2,2
OE 2,2
seek:
RX_OR_IDLE recover
BRRX 165, command
JMP seek
command:
RX_OR recover
BRRX 1, handler0
JMP seek
handler0:
RX_OR recover
MOV_RX_TX
checksum0:
RX_OR recover
XOR_RX_IMM 1
BR_TX_RX send
JMP seek
send:
LOOP 8
OUT 2,0
DELAY 173
bit:
TXBIT P1,LSB
DELAY 172
DJNZ bit
OUT 2,2
DELAY 171
XOR_RX_IMM 1
MOV_RX_TX
second:
LOOP 8
OUT 2,0
DELAY 173
bit2:
TXBIT P1,LSB
DELAY 172
DJNZ bit2
OUT 2,2
DELAY 171
JMP seek
recover:
RX_DISCARD
JMP seek
