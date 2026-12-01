"""USB low-speed digital receive and transaction prototype at 24 MHz."""

from collections import deque
from dataclasses import dataclass
from enum import IntEnum


BIT_TICKS = 16
SYNC = 0x80
MAX_PAYLOAD = 8
REPLY_TICKS = 4 * BIT_TICKS
TRANSACTION_TIMEOUT = 18 * BIT_TICKS
# Prototype thresholds in sampled 24 MHz clocks.
RESET_TICKS = 72
MIN_EOP_TICKS = 16
MAX_EOP_TICKS = 40
CRC5_POLY = 0x14
CRC16_POLY = 0xA001
# Residues after processing the received CRC bits, before the final XOR.
CRC5_RESIDUE = 0x06
CRC16_RESIDUE = 0xB001


class Line(IntEnum):
    J = 0
    K = 1
    SE0 = 2
    SE1 = 3


class PID(IntEnum):
    OUT = 0x1
    ACK = 0x2
    DATA0 = 0x3
    IN = 0x9
    NAK = 0xA
    DATA1 = 0xB
    SETUP = 0xD
    STALL = 0xE


TOKENS = (PID.OUT, PID.IN, PID.SETUP)
DATA = (PID.DATA0, PID.DATA1)


def _crc_step(state: int, bit: int, polynomial: int) -> int:
    return (state >> 1) ^ (polynomial if (state ^ bit) & 1 else 0)


def _crc(value: int, bits: int, width: int, polynomial: int) -> int:
    mask = (1 << width) - 1
    state = mask
    for _ in range(bits):
        state = _crc_step(state, value & 1, polynomial)
        value >>= 1
    return state ^ mask


def crc5(token: int) -> int:
    return _crc(token, 11, 5, CRC5_POLY)


def crc16(payload: bytes) -> int:
    return _crc(int.from_bytes(payload, "little"), 8 * len(payload), 16, CRC16_POLY)


@dataclass(frozen=True)
class Packet:
    pid: PID
    data: bytes = b""
    address: int | None = None
    endpoint: int | None = None


def _decode_packet(raw: bytearray, crc_state: int) -> Packet:
    """Validate framing using the accumulated CRC state."""
    if len(raw) < 2 or raw[0] != SYNC:
        raise ValueError("sync")
    tag = raw[1] & 0xF
    if raw[1] >> 4 != (tag ^ 0xF):
        raise ValueError("pid")
    try:
        pid = PID(tag)
    except ValueError:
        raise ValueError("pid") from None

    body = raw[2:]
    if pid in TOKENS:
        if len(body) != 2:
            raise ValueError("token length")
        token = int.from_bytes(body, "little")
        fields = token & 0x7FF
        if crc_state != CRC5_RESIDUE:
            raise ValueError("crc5")
        return Packet(pid, address=fields & 0x7F, endpoint=fields >> 7)
    if pid in DATA:
        if not 2 <= len(body) <= MAX_PAYLOAD + 2:
            raise ValueError("data length")
        if crc_state != CRC16_RESIDUE:
            raise ValueError("crc16")
        return Packet(pid, bytes(body[:-2]))
    if body:
        raise ValueError("handshake length")
    return Packet(pid)


def encode_reply(packet: Packet) -> tuple[Line, ...]:
    """Encode DATA or a handshake through its trailing J bit."""
    if packet.pid in TOKENS:
        raise ValueError("reply cannot be a token")
    raw = bytes((SYNC, ((packet.pid ^ 0xF) << 4) | packet.pid))
    if packet.pid in DATA:
        if len(packet.data) > MAX_PAYLOAD:
            raise ValueError("data length")
        raw += packet.data + crc16(packet.data).to_bytes(2, "little")
    elif packet.data:
        raise ValueError("handshake length")

    line = Line.J
    ones = 0
    symbols = []
    for byte in raw:
        for bit in range(8):
            if byte & (1 << bit):
                ones += 1
            else:
                line = Line.K if line == Line.J else Line.J
                ones = 0
            symbols.append(line)
            if ones == 6:
                line = Line.K if line == Line.J else Line.J
                symbols.append(line)
                ones = 0
    return (*symbols, Line.SE0, Line.SE0, Line.J)


ACK_WIRE = encode_reply(Packet(PID.ACK))
NAK_WIRE = encode_reply(Packet(PID.NAK))
STALL_WIRE = encode_reply(Packet(PID.STALL))


@dataclass(frozen=True)
class Reception:
    start: int
    end: int
    packet: Packet | None = None
    error: str | None = None


class Receiver:
    """Sample two-clock delayed J/K/SE0/SE1 and emit one event per packet."""

    def __init__(self) -> None:
        self.cycle = -1
        self._sync = deque((Line.J, Line.J))
        self.line = Line.J
        self._start = None
        self._se0 = None
        self._last_edge = 0
        self._sample_at = 0
        self._sampled_line = Line.J
        self._raw = bytearray()
        self._byte = self._bits = self._ones = 0
        self._crc_state = self._crc_poly = 0
        self._error = None

    @property
    def busy(self) -> bool:
        return self._start is not None or self._se0 is not None

    def tick(self, pad: Line) -> Reception | None:
        self.cycle += 1
        previous = self.line
        self.line = self._sync.popleft()
        self._sync.append(pad)

        if self.line == Line.SE0:
            if self._se0 is None:
                self._se0 = self.cycle
            if self.cycle - self._se0 == RESET_TICKS - 1:
                self._start = None
                return Reception(self._se0, self.cycle, error="bus reset")
            return None

        if self._se0 is not None:
            width = self.cycle - self._se0
            self._se0 = None
            if self._start is not None:
                if self.line != Line.J or not MIN_EOP_TICKS <= width <= MAX_EOP_TICKS:
                    return self._finish("eop")
                if self._bits or self._ones == 6:
                    return self._finish("stuff" if self._ones == 6 else "partial byte")
                return self._finish()
            # An idle SE0 followed by J can be a low-speed keep-alive.
            return None

        if self._start is None:
            if previous == Line.J and self.line == Line.K:
                self._start = self.cycle
                self._raw.clear()
                self._byte = self._bits = self._ones = 0
                self._error = None
                self._crc_state = self._crc_poly = 0
                self._sampled_line = Line.J
            else:
                return None

        if self.line == Line.SE1:
            self._error = self._error or "se1"
            return None
        if self.line != previous:
            self._last_edge = self.cycle
            self._sample_at = self.cycle + BIT_TICKS // 2
        if self.cycle - self._last_edge >= 8 * BIT_TICKS:
            self._error = self._error or "missing eop"
            return None
        if self.cycle == self._sample_at:
            self._sample_at += BIT_TICKS
            if self._error is None:
                self._sample_bit()
        return None

    def _sample_bit(self) -> None:
        bit = int(self.line == self._sampled_line)
        self._sampled_line = self.line
        if self._ones == 6:
            if bit:
                self._error = "stuff"
            self._ones = 0
            return

        self._ones = self._ones + 1 if bit else 0
        if self._crc_poly:
            self._crc_state = _crc_step(self._crc_state, bit, self._crc_poly)
        self._byte |= bit << self._bits
        self._bits += 1
        if self._bits == 8:
            if len(self._raw) == MAX_PAYLOAD + 4:
                self._error = "packet length"
            else:
                self._raw.append(self._byte)
                if len(self._raw) == 1 and self._byte != SYNC:
                    self._error = "sync"
                if len(self._raw) == 2:
                    tag = self._byte & 0xF
                    if tag in TOKENS:
                        self._crc_state, self._crc_poly = 0x1F, CRC5_POLY
                    elif tag in DATA:
                        self._crc_state, self._crc_poly = 0xFFFF, CRC16_POLY
            self._byte = self._bits = 0

    def _finish(self, error: str | None = None) -> Reception:
        start = self._start
        assert start is not None
        self._start = None
        error = self._error or error
        packet = None
        if error is None:
            try:
                packet = _decode_packet(self._raw, self._crc_state)
            except ValueError as invalid:
                error = str(invalid)
        return Reception(start, self.cycle, packet, error)


class Device:
    """Transaction model with EP0 control slots and one EP1 interrupt IN slot."""

    def __init__(self, address: int = 0) -> None:
        if not 0 <= address < 128:
            raise ValueError("address must be seven bits")
        self.receiver = Receiver()
        self._interrupt_enabled = True
        self._control_status_ready = None
        self._reset_bus()
        self.address = address
        self.last_reception = None

    def _reset_bus(self) -> None:
        self.address = 0
        self._setup = self._out = None
        self._in_slots = [None, None]
        self._in_pid = [PID.DATA0, PID.DATA0]
        self._in_acked = 0
        self._control_final_sent = False
        self._out_pid = PID.DATA0
        self._control_stalled = self._interrupt_halted = False
        self._out_token = None
        self._ack = None
        self._response = ()
        self._launch = 0
        self._response_endpoint = None

    def in_ready(self, endpoint: int) -> bool:
        return self._in_slots[endpoint] is None

    def in_acknowledged(self, endpoint: int) -> bool:
        return bool(self._in_acked & (1 << endpoint))

    def stall_control(self) -> None:
        self._control_stalled = True
        self._in_slots[0] = None

    def complete_control_read(self) -> None:
        """Release the final IN slot when the host completes the OUT status."""
        self._in_slots[0] = None

    def set_control_status_ready(self, ready: bool) -> None:
        """Limit EP0 OUT to the status stage when running a read-only policy."""
        self._control_status_ready = ready
        if not ready:
            self._control_final_sent = False

    def configure_interrupt_in(self, enabled: bool) -> None:
        self._interrupt_enabled = enabled
        self._interrupt_halted = False
        self._in_slots[1] = None
        self._in_pid[1] = PID.DATA0

    def halt_interrupt_in(self, halted: bool) -> None:
        self._interrupt_halted = halted
        self._in_slots[1] = None
        if not halted:
            self._in_pid[1] = PID.DATA0

    def queue_in(self, endpoint: int, payload: bytes) -> bool:
        """Commit one immutable payload. Return False if its slot is occupied."""
        if endpoint not in (0, 1):
            raise ValueError("IN endpoint must be 0 or 1")
        if len(payload) > MAX_PAYLOAD:
            raise ValueError("data length")
        if self._in_slots[endpoint] is not None:
            return False
        self._in_slots[endpoint] = encode_reply(Packet(self._in_pid[endpoint], bytes(payload)))
        return True

    def take_setup(self) -> bytes | None:
        payload, self._setup = self._setup, None
        return payload

    def take_out(self) -> bytes | None:
        payload, self._out = self._out, None
        return payload

    def tick(self, pad: Line) -> Line | None:
        """Advance a clock and return a driven line state or None for release."""
        self._in_acked = 0
        cycle = self.receiver.cycle + 1
        driving = self._response and cycle > self._launch
        event = self.receiver.tick(Line.J if driving else pad)
        if event is not None:
            self.last_reception = event
            self._receive(event)

        if not self._response or cycle < self._launch:
            return None
        if cycle == self._launch:
            if pad != Line.J or self.receiver.line != Line.J or self.receiver.busy:
                self._response = ()
                return None
            if self._response_endpoint is not None:
                eop = cycle + (len(self._response) - 1) * BIT_TICKS
                self._ack = (self._response_endpoint, eop)
                if self._response_endpoint == 0 and self._control_status_ready:
                    self._control_final_sent = True

        index = (cycle - self._launch) // BIT_TICKS
        if index == len(self._response):
            self._response = ()
            return None
        return self._response[index]

    def _schedule(self, event: Reception, symbols: tuple[Line, ...], endpoint: int | None = None) -> None:
        self._response = symbols
        self._launch = event.end + REPLY_TICKS
        self._response_endpoint = endpoint

    @staticmethod
    def _in_window(start: int, previous_end: int) -> bool:
        return 2 * BIT_TICKS <= start - previous_end < TRANSACTION_TIMEOUT

    def _receive(self, event: Reception) -> None:
        if event.error == "bus reset":
            self._reset_bus()
            return
        if self._response:
            return

        # A token or malformed packet replaces the preceding transaction context.
        out_token, self._out_token = self._out_token, None
        ack, self._ack = self._ack, None
        packet = event.packet
        if packet is None:
            return

        if packet.pid in TOKENS:
            if packet.address != self.address:
                return
            if packet.pid == PID.IN and packet.endpoint in (0, 1):
                endpoint = packet.endpoint
                if endpoint == 1 and not self._interrupt_enabled:
                    return
                stalled = self._control_stalled if endpoint == 0 else self._interrupt_halted
                if stalled:
                    self._schedule(event, STALL_WIRE)
                    return
                symbols = self._in_slots[endpoint]
                if symbols is None:
                    self._schedule(event, NAK_WIRE)
                else:
                    self._schedule(event, symbols, endpoint)
            elif packet.pid in (PID.OUT, PID.SETUP) and packet.endpoint == 0:
                self._out_token = (packet.pid, event.end)
        elif packet.pid in DATA and out_token is not None:
            token_pid, token_end = out_token
            if self._in_window(event.start, token_end):
                self._receive_out(event, packet, token_pid)
        elif packet.pid == PID.ACK and ack is not None:
            endpoint, eop = ack
            if self._in_window(event.start, eop) and self._in_slots[endpoint] is not None:
                self._in_slots[endpoint] = None
                self._in_pid[endpoint] = _toggle(self._in_pid[endpoint])
                self._in_acked |= 1 << endpoint

    def _receive_out(self, event: Reception, packet: Packet, token_pid: PID) -> None:
        if token_pid == PID.SETUP:
            if packet.pid != PID.DATA0 or len(packet.data) != MAX_PAYLOAD:
                return
            self._setup = packet.data
            self._out = self._in_slots[0] = None
            self._out_pid = self._in_pid[0] = PID.DATA1
            self._control_stalled = False
            self._control_final_sent = False
        elif self._control_stalled:
            self._schedule(event, STALL_WIRE)
            return
        elif packet.pid == self._out_pid:
            if self._control_status_ready is not None and not (
                self._control_status_ready and self._control_final_sent
            ):
                self._schedule(event, NAK_WIRE)
                return
            if self._control_status_ready is True and packet.data:
                self.stall_control()
                self._schedule(event, STALL_WIRE)
                return
            if self._out is not None:
                self._schedule(event, NAK_WIRE)
                return
            self._out = packet.data
            self._control_final_sent = False
            self._out_pid = _toggle(self._out_pid)
        # A valid duplicate OUT is acknowledged without writing the slot.
        self._schedule(event, ACK_WIRE)


def _toggle(pid: PID) -> PID:
    return PID.DATA1 if pid == PID.DATA0 else PID.DATA0
