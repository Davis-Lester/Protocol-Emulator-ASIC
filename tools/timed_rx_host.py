"""Host SPI helpers for the independent, runtime-configurable serial receiver."""

from typing import NamedTuple

from tools.spi_host import command


class TimedRxStatus(NamedTuple):
    count: int
    enabled: bool
    framing_error: bool
    overrun: bool
    engine_owner: bool = False


def configure(exchange, *, pin, bit_ticks, width=8, idle_high=True):
    """Arm a receive profile while the instruction engine is stopped."""
    if type(pin) is not int or pin not in range(8):
        raise ValueError("pin must be 0-7")
    if type(bit_ticks) is not int or not 4 <= bit_ticks <= 65535:
        raise ValueError("bit_ticks must be 4-65535")
    if type(width) is not int or not 1 <= width <= 8 or type(idle_high) is not bool:
        raise ValueError("width must be 1-8 and idle_high must be a boolean")
    control = (int(idle_high) << 7) | ((width - 1) << 4) | (pin << 1) | 1
    command(exchange, 0x0E, bit_ticks.to_bytes(2, "big") + bytes((control,)))


def disable(exchange):
    """Disarm and flush the receiver while the instruction engine is stopped."""
    command(exchange, 0x0E, bytes(3))


def status(exchange):
    """Read occupancy and sticky error flags. Older hardware rejects this command."""
    flags, = command(exchange, 0x0F, read=1)
    return TimedRxStatus(flags & 3, bool(flags & 4), bool(flags & 8), bool(flags & 16), bool(flags & 32))


def set_owner(exchange, *, engine):
    """Select the FIFO consumer while stopped and flush pending RX traffic."""
    if type(engine) is not bool:
        raise ValueError("engine must be a boolean")
    command(exchange, 0x11, bytes((int(engine),)))


def read(exchange):
    """Pop one byte. An empty FIFO raises the SPI transport's OSError."""
    value, = command(exchange, 0x10, read=1)
    return value
