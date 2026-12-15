; PRIVATE ISA, software model only. P2 UART RX, P1 UART TX.
OUT 2,2
OE 2,2
seek:
RX_OR_IDLE recover
BRRX 165, command
JMP seek
command:
RX_OR recover
BRRX 1, length
JMP recover
length:
RX_OR recover
BR_RX_GT_CAP recover
COUNT_RX
CRC_INIT 1
CRC_FEED_IMM 1
CRC_STEP
CRC_FEED 1
CRC_STEP
payload:
BR_COUNT_ZERO checksum_hi
RX_OR recover
BUF_APPEND_RX
CRC_FEED 0
CRC_STEP
COUNT_DEC
JMP payload
checksum_hi:
RX_OR recover
CRC_TX 0
BR_TX_RX checksum_lo
JMP recover
checksum_lo:
RX_OR recover
CRC_TX 1
BR_TX_RX send
JMP recover
send:
LOAD_TX 90
CALL uart
LOAD_TX 1
CALL uart
LEN_TX
CALL uart
BUF_REWIND
reply:
BR_BUF_END trailer
BUF_READ_RX
MOV_RX_TX
CALL uart
JMP reply
trailer:
CRC_TX 0
CALL uart
CRC_TX 1
CALL uart
JMP seek
recover:
RX_DISCARD
JMP seek
uart:
LOOP 8
OUT 2,0
DELAY 173
bit:
TXBIT P1,LSB
DELAY 172
DJNZ bit
OUT 2,2
DELAY 171
RET
