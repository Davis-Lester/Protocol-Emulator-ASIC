; Single-drop target already in SWD mode, 20 MHz engine, push-pull P3/P2.
; P3 = SWCLK (read back at pin), P2 = SWDIO.
    OUT 12,4
    OE 12,12
; @SWJ_SELECT@
    LOOP 56
line_reset:
    DELAY 8
    OUT 8,8
    DELAY 9
    OUT 8,0
    DJNZ line_reset
    OUT 4,0
    LOOP 2
reset_idle:
    DELAY 8
    OUT 8,8
    DELAY 9
    OUT 8,0
    DJNZ reset_idle
    LOAD_TX 0xa5          ; Start, DP, read, address 00, parity 1, stop, park.
    LOOP 8
request:
    TXBIT P2,LSB
    DELAY 8
    OUT 8,8
    DELAY 9
    OUT 8,0
    DJNZ request
    OE 4,0                ; Release SWDIO before clocking turnaround.
    DELAY 8
    OUT 8,8
    DELAY 9
    OUT 8,0
receive:
    GET_TX 0              ; Wait with clock low. 1 samples a bit, 0 ends reception.
    DELAY 8               ; Allow the target path and input synchronizer to settle.
    CLEAR_RX
    RXBIT P2,MSB          ; Capture settled target data just before the rising edge.
    TXBIT P3,LSB          ; Only a sample token raises the clock.
    DELAY 9
    BRPIN P3,0,return_bus
    OUT 8,0
    PUT_RX 0              ; One received bit in bit zero. Backpressure with clock low.
    JMP receive
return_bus:
    OUT 8,8               ; One turnaround clock before taking back SWDIO.
    DELAY 9
    OUT 8,0
    OUT 4,0
    OE 4,4
    LOOP 8
end_idle:
    DELAY 8
    OUT 8,8
    DELAY 9
    OUT 8,0
    DJNZ end_idle
    HALT
