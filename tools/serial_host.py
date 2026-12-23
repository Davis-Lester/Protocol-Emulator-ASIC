"""Capability-aware host loader and completion checks for packed serial."""

import argparse
import math
from time import monotonic, sleep

from tools.assembler import disassemble, read_hex
from tools.spi_host import command


def load(exchange, words, *, half_period, fifo_timeout, open_drain=0, packet_timeout=3000):
    """Configure v2 and commit an image while leaving the engine stopped."""
    words = tuple(words)
    disassemble(words, isa=2)
    if (type(half_period) is not int or not 3 <= half_period <= 65535
            or type(fifo_timeout) is not int or not 1 <= fifo_timeout <= 65535):
        raise ValueError("half-period must be 3-65535 and timeout must be 1-65535")
    if type(packet_timeout) is not int or not 1 <= packet_timeout <= 65535:
        raise ValueError("packet timeout must be 1-65535")
    mask = bytes((open_drain,))
    active, features = command(exchange, 0x0C, read=2)
    if active not in (1, 2) or not features & 1:
        raise OSError("Packed serial capability is unavailable")
    if any(word&0xF000FF in (0xE0007A,0xE0008A) for word in words) and not features&32:
        raise OSError('Queued transfer capability unavailable')
    needs_autonomous = any(word >> 20 == 14 and (word & 15 == 2 or word == 0xE00006)
                           for word in words)
    if needs_autonomous and not features & 2:
        raise OSError("Autonomous timed receive capability is unavailable")
    if any(word&0xF000FF==0xE0006A for word in words) and not features&16:
        raise OSError('Autonomous TX capability is unavailable')
    needs_byte = any(word & 0xF000FF == 0xE0005A for word in words)
    if needs_byte and features & 15 != 15:
        raise OSError('Byte/CRC operations capability is unavailable')
    needs_packet = needs_byte or any(word & 0xFF00FF == 0xE0003A or word & 0xFFC0FF == 0xE0004A
                       or word & 0xFFC0BF == 0xE0000E or word == 0xE0001E for word in words)
    if needs_packet and features & 7 != 7:
        raise OSError("Packet operations capability is unavailable")
    command(exchange, 1)
    command(exchange, 9)
    command(exchange, 0x0D, half_period.to_bytes(2, "big") + fifo_timeout.to_bytes(2, "big"))
    active, _ = command(exchange, 0x0C, read=2)
    if active != 2:
        raise OSError("Hardware did not select ISA v2")
    if needs_packet:
        command(exchange, 0x12, packet_timeout.to_bytes(2, "big"))
    command(exchange, 5, mask)
    command(exchange, 2, bytes((len(words),)))
    for word in words:
        command(exchange, 3, word.to_bytes(3, "big"))
    command(exchange, 4)


def start(exchange):
    command(exchange, 6)


def read_result(exchange, count, *, timeout=1.0):
    """Read a finite program's result after natural completion and fault check.

    Use after an accepted START. The host owns this command stream from START
    through completion. Streaming workloads service the FIFOs separately.
    """
    if type(count) is not int or count not in range(5) or not math.isfinite(timeout) or timeout <= 0:
        raise ValueError("expect 0-4 bytes and a positive timeout")
    deadline = monotonic() + timeout
    while True:
        version, flags, fault, _, _, received = command(exchange, 0, read=6)
        if version != 2:
            raise OSError("ISA changed during execution")
        if fault or flags & 2:
            raise OSError(f"Engine fault {fault:#04x}")
        if not flags & 1:
            if received != count:
                raise OSError(f"Expected {count} result bytes, got {received}")
            return command(exchange, 0x0B, bytes((count,)), read=count) if count else b""
        if monotonic() >= deadline:
            command(exchange, 1)
            raise TimeoutError("Packed program did not finish")
        sleep(0.001)


def main(argv=None):
    parser = argparse.ArgumentParser(description="Run a finite v2 program through an FT232H host adapter")
    parser.add_argument("image", help="hex image from tools.assembler --isa 2")
    parser.add_argument("--half-period", type=int, required=True, help="packed clock half-period in engine cycles")
    parser.add_argument("--fifo-timeout", type=int, default=65535)
    parser.add_argument("--packet-timeout", type=int, default=3000)
    parser.add_argument("--open-drain", type=lambda value: int(value, 0), default=0)
    parser.add_argument("--result-bytes", type=int, choices=range(5), default=0)
    parser.add_argument("--timeout", type=float, default=2.0, help="host completion deadline in seconds")
    parser.add_argument("--url", default="ftdi://ftdi:232h/1")
    args = parser.parse_args(argv)
    if not math.isfinite(args.timeout) or args.timeout <= 0:
        parser.error("--timeout must be finite and positive")

    from tools.swd_host import spi_frame

    try:
        from pyftdi.gpio import GpioSyncController
    except ImportError:
        parser.exit(1, "Install the USB backend with python -m pip install pyftdi\n")
    gpio = GpioSyncController()
    try:
        words = read_hex(args.image)
        gpio.configure(args.url, direction=0x0b, frequency=100_000, initial=0x08)

        def exchange(frame):
            return spi_frame(gpio.exchange, frame)

        load(exchange, words, half_period=args.half_period, fifo_timeout=args.fifo_timeout,
             open_drain=args.open_drain, packet_timeout=args.packet_timeout)
        start(exchange)
        result = read_result(exchange, args.result_bytes, timeout=args.timeout)
        print(f"PASS ISA v2, {len(result)} result bytes")
        if result:
            print(result.hex(" "))
        return 0
    except (OSError, ValueError, RuntimeError) as exc:
        parser.exit(1, f"Packed serial run failed: {exc}\n")
    finally:
        gpio.close()


if __name__ == "__main__":
    raise SystemExit(main())
