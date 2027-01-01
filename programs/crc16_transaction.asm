; Stop-and-wait CRC16 requests A5 seq len data crc_hi crc_lo. Start at seq 1.
; One immutable request outstanding. No stale frames across sequence reuse.
; LOOP state 2 = fresh, 1 = last A, 3 = last B. Parse never modifies it.
; ACK 51/52 + incoming CRC. Same-seq packets MUST be exact retransmissions.
; Use timed RX P2, autonomous TX P1, queued mode-0 SPI P3..6 with timeout 0.
init:
LOOP 2
seek:
RX_OR_IDLE discard
BRRX 165, header
JMP seek
header:
RX_OR discard
BRRX 1, a
BRRX 2, b
discard:
RX_DISCARD
JMP seek
a:
CALL parse
BR_BUF_END seek
; A previous A decrements to zero. Reply again without touching the peripheral.
DJNZ do_a
JMP ack_a
do_a:
CALL send
ack_a:
LOOP 1
TX_IMM 81
JMP ack
b:
CALL parse
BR_BUF_END seek
DJNZ prev_b
CALL send
JMP ack_b
prev_b:
DJNZ ack_b
JMP init
ack_b:
LOOP 3
TX_IMM 82
ack:
CRC_TX 0
TX_PUT
CRC_TX 1
TX_PUT
JMP seek
; Blocking completion per byte. The sender must wait for ACK or timeout.
send:
BR_BUF_END done
BUF_READ_RX
XFER_RX
XFER_POP
JMP send
done:
RET
parse:
CRC_INIT 1
CRC_FEED 0
CRC_STEP
RX_OR bad
BRRX 0, bad
BR_RX_GT_CAP bad
COUNT_RX
CRC_FEED 0
CRC_STEP
payload:
RX_OR bad
BUF_APPEND_RX
CRC_FEED 0
CRC_STEP
COUNT_DEC
BR_COUNT_ZERO hi
JMP payload
hi:
RX_OR bad
CRC_TX 0
BR_TX_RX lo
JMP bad
lo:
RX_OR bad
CRC_TX 1
BR_TX_RX valid
bad:
; Signal parse failure with an empty buffer, leaving the return stack intact.
RX_DISCARD
CLEAR_RX
COUNT_RX
valid:
RET
