"""Cycle model for a 10 Mb/s Ethernet MAC with synchronous PHY RX_DV."""

from collections import Counter
from dataclasses import dataclass


TICKS_PER_DIBIT = 10
TICKS_PER_BYTE = 4 * TICKS_PER_DIBIT
INTERFRAME_GAP = 480  # 96 bit times at five reference clocks per bit.
MIN_FRAME = 64  # Includes the four FCS bytes.
MAX_FRAME = 128
HEADER = 14
FCS = 4
PREAMBLE = b"\x55" * 7 + b"\xd5"
CRC_SEED = 0xffffffff
CRC_RESIDUE = 0xdebb20e3  # State before final XOR after processing body and FCS.


def _crc_byte(state, byte):
    state ^= byte
    for _ in range(8):
        state = (state >> 1) ^ (0xedb88320 if state & 1 else 0)
    return state


def ethernet_fcs(frame):
    """Return the four FCS octets in wire order for a frame body."""
    state = CRC_SEED
    for byte in frame:
        state = _crc_byte(state, byte)
    return (state ^ CRC_SEED).to_bytes(FCS, "little")


@dataclass(frozen=True)
class TxPins:
    en: bool
    data: int


IDLE = TxPins(False, 0)
ACTIVE = tuple(TxPins(True, dibit) for dibit in range(4))


class RmiiMac:
    """One TX slot and one RX slot. Each tick consumes a 50 MHz pin sample."""

    def __init__(self):
        self.reset()

    def reset(self):
        """Discard pending and active frames and clear packet counters."""
        self._tx_frame = None
        self._tx_tick = 0
        self._tx_gap = 0
        self._rx_frame = None
        self._rx_active = False
        self._start_rx()
        self.tx_sent = 0
        self.rx_received = 0
        self.rx_drops = Counter()

    @property
    def tx_busy(self):
        return self._tx_frame is not None

    @property
    def rx_pending(self):
        return self._rx_frame is not None

    def queue_tx(self, frame):
        """Commit a complete header and payload. Pad and append the FCS."""
        if self.tx_busy:
            raise BufferError("TX slot occupied")
        if not isinstance(frame, (bytes, bytearray, memoryview)):
            raise TypeError("TX frame must be bytes-like")
        frame = bytes(frame)
        if not HEADER <= len(frame) <= MAX_FRAME - FCS:
            raise ValueError("TX frame must contain 14 to 124 bytes before FCS")
        body = frame.ljust(MIN_FRAME - FCS, b"\x00")
        self._tx_frame = body + ethernet_fcs(body)

    def take_rx(self):
        """Read and free a validated frame, with the received FCS removed."""
        frame = self._rx_frame
        self._rx_frame = None
        return frame

    def tick(self, *, rx_dv=False, rxd=0, rx_er=False):
        """Consume one PHY input sample and return TX pins for the tick."""
        if not isinstance(rxd, int) or not 0 <= rxd <= 3:
            raise ValueError("RXD must be a two-bit value")
        self._receive(rx_dv, rxd, rx_er)
        return self._transmit()

    def _transmit(self):
        if self._tx_gap:
            self._tx_gap -= 1
            return IDLE
        if self._tx_frame is None:
            return IDLE
        byte_index, within_byte = divmod(self._tx_tick, TICKS_PER_BYTE)
        if byte_index < len(PREAMBLE):
            byte = PREAMBLE[byte_index]
        else:
            byte = self._tx_frame[byte_index - len(PREAMBLE)]
        pins = ACTIVE[(byte >> (2 * (within_byte // TICKS_PER_DIBIT))) & 3]
        self._tx_tick += 1
        if self._tx_tick == (len(PREAMBLE) + len(self._tx_frame)) * TICKS_PER_BYTE:
            self._tx_frame = None
            self._tx_tick = 0
            self._tx_gap = INTERFRAME_GAP
            self.tx_sent += 1
        return pins

    def _start_rx(self):
        # Reserve the receive slot when RX_DV rises.
        self._rx_drop = "no_buffer" if self.rx_pending else None
        self._rx_phase = 0
        self._rx_preamble = 0
        self._rx_in_body = False
        self._rx_bytes = bytearray()
        self._rx_crc = CRC_SEED
        self._rx_byte = 0
        self._rx_bits = 0

    def _receive(self, valid, dibit, error):
        if valid:
            if not self._rx_active:
                self._start_rx()
                self._rx_active = True
            if self._rx_drop is None:
                if error:
                    self._rx_drop = "phy_error"
                elif self._rx_phase == TICKS_PER_DIBIT // 2:
                    self._sample_dibit(dibit)
            self._rx_phase = (self._rx_phase + 1) % TICKS_PER_DIBIT
        elif self._rx_active:
            self._finish_rx()
            self._rx_active = False

    def _sample_dibit(self, dibit):
        if not self._rx_in_body:
            # Match the terminator within a full or shortened preamble.
            if dibit == 1 and self._rx_preamble < 31:
                self._rx_preamble += 1
            elif dibit == 3 and self._rx_preamble >= 7:
                self._rx_in_body = True
            else:
                self._rx_drop = "preamble"
            return
        self._rx_byte |= dibit << self._rx_bits
        self._rx_bits += 2
        if self._rx_bits == 8:
            if len(self._rx_bytes) == MAX_FRAME:
                self._rx_drop = "oversize"
                return
            self._rx_bytes.append(self._rx_byte)
            self._rx_crc = _crc_byte(self._rx_crc, self._rx_byte)
            self._rx_byte = self._rx_bits = 0

    def _finish_rx(self):
        reason = self._rx_drop
        if reason is None:
            if not self._rx_in_body:
                reason = "preamble"
            elif self._rx_phase or self._rx_bits:
                reason = "alignment"
            elif len(self._rx_bytes) < MIN_FRAME:
                reason = "runt"
            elif self._rx_crc != CRC_RESIDUE:
                reason = "fcs"
        if reason is None:
            self._rx_frame = bytes(self._rx_bytes[:-FCS])
            self.rx_received += 1
        else:
            self.rx_drops[reason] += 1
        self._rx_bytes.clear()
