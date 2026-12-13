"""Packet-slot operations over the RMII mode's existing SPI link."""

from dataclasses import dataclass

from tools.spi_host import command

STATUS, TX_WRITE, TX_COMMIT, TX_ABORT, RX_READ, RX_SEEK, RX_RELEASE = range(0x60, 0x67)


@dataclass(frozen=True)
class Status:
    tx_ready: bool
    tx_busy: bool
    tx_done: bool
    rx_pending: bool
    rx_drop: int
    tx_staged: int
    rx_length: int
    rx_index: int


def status(exchange):
    flags, drop, staged, length, index = command(exchange, STATUS, read=5)
    return Status(bool(flags & 1), bool(flags & 2), bool(flags & 4),
                  bool(flags & 8), drop, staged, length, index)


def stage_frame(exchange, frame):
    """Replace pending TX staging with a frame excluding padding and FCS."""
    if not isinstance(frame, (bytes, bytearray, memoryview)):
        raise TypeError("Ethernet frame must be bytes-like")
    frame = bytes(frame)
    if not 14 <= len(frame) <= 124:
        raise ValueError("Ethernet frame must contain 14 to 124 bytes before padding and FCS")
    abort_tx(exchange)
    for index in range(0, len(frame), 4):
        command(exchange, TX_WRITE, frame[index:index + 4])


def commit_tx(exchange):
    """Commit the staged frame once. A failed exchange can leave TX committed."""
    command(exchange, TX_COMMIT)


def abort_tx(exchange):
    command(exchange, TX_ABORT)


def read_frame(exchange):
    """Read the owned frame, including any padding, and keep its slot owned."""
    current = status(exchange)
    if not current.rx_pending:
        return None
    if not 60 <= current.rx_length <= 124:
        raise OSError(f"Invalid RMII receive length {current.rx_length}")
    command(exchange, RX_SEEK, b"\x00")
    return b"".join(command(exchange, RX_READ, read=1) for _ in range(current.rx_length))


def release_rx(exchange):
    command(exchange, RX_RELEASE)
