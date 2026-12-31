; CRC16 UART reply and SPI forwarding. Engine owns timed RX, TX and SPI.
; SPI readbacks are discarded only where rx_shift is dead.
; Wake on completion, UART error or UART data, including after the last packet.
seek:
EVENT_WAIT 49
BR_EVENT 1, drain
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
BR_EVENT 1, collect
next_byte:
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
TX_IMM 90
TX_IMM 1
LEN_TX
TX_PUT
BUF_REWIND
reply:
BR_EVENT 1, collect_tx
next_tx:
BR_BUF_END trailer
BUF_READ_RX
XFER_RX
TX_RX
JMP reply
trailer:
CRC_TX 0
TX_PUT
CRC_TX 1
TX_PUT
JMP seek
recover:
RX_DISCARD
JMP seek
drain:
XFER_POP
JMP seek
collect:
XFER_POP
JMP next_byte
collect_tx:
XFER_POP
JMP next_tx
