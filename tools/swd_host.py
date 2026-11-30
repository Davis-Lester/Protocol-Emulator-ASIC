"""Load a DPIDR program and read one target ID through an FT232H USB adapter."""

import argparse
import math
import sys
from time import monotonic

from tools.swd import SWDError, SWDWait, dpidr_program, read_dpidr


class EngineSPI:
    def __init__(self, exchange, timeout):
        self.exchange = exchange
        self.timeout = timeout

    def command(self, op, data=b"", read=0):
        request = bytes((op, len(data))) + data
        frame = request + bytes(2 + read)
        samples = self.exchange(frame)
        if len(samples) != len(frame):
            raise OSError("Short SPI frame")
        status, length = samples[len(request):len(request) + 2]
        if status:
            raise OSError(f"Engine SPI command {op:#04x} returned status {status}")
        if length != read:
            raise OSError(f"Engine SPI command {op:#04x} returned length {length}, expected {read}")
        return samples[len(request) + 2:]

    def write_tx_burst(self, data):
        data = bytes(data)
        if not 1 <= len(data) <= 4:
            raise ValueError("TX burst requires 1-4 bytes")
        self.command(0x0a, data)

    def read_rx_burst(self, count):
        if type(count) is not int or not 1 <= count <= 4:
            raise ValueError("RX burst requires a count from 1 to 4")
        return self.command(0x0b, bytes((count,)), read=count)

    def status(self):
        version, flags, fault, pc, _, _ = self.command(0, read=6)
        if version != 1:
            raise OSError(f"Unexpected engine version {version}")
        return flags, fault, pc

    def wait(self, flag=0):
        """Wait for the specified FIFO flag while running, or for HALT with flag=0."""
        deadline = monotonic() + self.timeout
        while True:
            flags, fault, pc = self.status()
            if flags & 2:
                raise OSError(f"Engine fault {fault} at PC {pc}")
            if not flags & 1:
                if flag:
                    raise OSError(f"Engine halted before FIFO transfer at PC {pc}")
                return
            if flags & flag:
                return
            if monotonic() >= deadline:
                raise TimeoutError(f"Timed out waiting for engine at PC {pc}")

    def load(self, select_swj):
        image = dpidr_program(select_swj=select_swj)
        self.command(2, bytes([len(image)]))
        for word in image:
            self.command(3, word.to_bytes(3, "big"))
        self.command(4)

    def write_tx(self, byte):
        self.wait(8)
        self.command(7, bytes([byte]))

    def read_rx(self):
        self.wait(4)
        sample = self.command(8, read=1)[0]
        if sample > 1:
            raise OSError(f"Invalid engine bit sample {sample}")
        return sample


def read_id(exchange, *, select_swj=False, wait_retries=0, timeout=2.0):
    """Read one ID on an exclusively owned engine. Retries count additional STARTs."""
    if type(wait_retries) is not int or wait_retries < 0:
        raise ValueError("wait_retries must be a nonnegative integer")
    if not math.isfinite(timeout) or timeout <= 0:
        raise ValueError("timeout must be finite and positive")
    engine = EngineSPI(exchange, timeout)
    if engine.status()[0] & 1:
        raise OSError("Engine already running")
    try:
        engine.command(9)  # CLEAR both FIFOs and any prior sticky fault.
        engine.load(select_swj)
        engine.command(5, b"\x00")  # Push-pull
        for attempt in range(wait_retries + 1):
            engine.command(6)
            try:
                value = read_dpidr(engine.write_tx, engine.read_rx, select_swj=select_swj)
            except SWDWait:
                engine.wait()  # Finish turnaround, idle and pin release before START.
                if attempt == wait_retries:
                    raise SWDWait(f"WAIT after {attempt + 1} attempt(s)") from None
                if select_swj:
                    select_swj = False
                    engine.load(False)  # Target is already in SWD after its first WAIT.
            except SWDError:
                engine.wait()  # Allow the target-error transaction to release its pins.
                raise
            else:
                engine.wait()
                return value
    except (Exception, KeyboardInterrupt) as exc:
        # A failed transfer can leave GET_TX waiting or a FIFO partially filled.
        try:
            engine.command(1)
            engine.command(9)
        except Exception as cleanup:
            raise OSError(f"{exc}. Engine STOP/CLEAR also failed: {cleanup}") from exc
        raise


def spi_frame(exchange_gpio, frame):
    """AD0 SCK, AD1 MOSI, AD2 MISO, AD3 CS_N. Four GPIO updates per SPI bit."""
    levels = bytearray([8, 0])  # CS high between frames, then low with SCK idle.
    for byte in frame:
        for shift in range(7, -1, -1):
            mosi = ((byte >> shift) & 1) << 1
            levels.extend((mosi, mosi, mosi | 1, mosi | 1))
    levels.extend((levels[-1] & 2, 0, 8))
    pins = exchange_gpio(bytes(levels))
    if len(pins) != len(levels):
        raise OSError("Short FTDI GPIO exchange")
    result = bytearray()
    for offset in range(2, 2 + len(frame) * 32, 32):
        byte = 0
        for i in range(offset + 3, offset + 32, 4):
            byte = (byte << 1) | ((pins[i] >> 2) & 1)
        result.append(byte)
    return bytes(result)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", default="ftdi://ftdi:232h/1", help="PyFtdi device URL")
    parser.add_argument("--swj", action="store_true", help="switch a JTAG target to SWD first")
    parser.add_argument("--wait-retries", type=int, default=0, help="extra attempts after WAIT (default 0)")
    parser.add_argument("--timeout", type=float, default=2.0, help="seconds per engine polling wait")
    args = parser.parse_args(argv)
    if args.wait_retries < 0 or not math.isfinite(args.timeout) or args.timeout <= 0:
        parser.error("supply a nonnegative retry count and a finite positive timeout")
    try:
        from pyftdi.gpio import GpioSyncController
    except ImportError:
        parser.exit(1, "Install the USB backend with python -m pip install pyftdi\n")
    gpio = GpioSyncController()
    try:
        gpio.configure(args.url, direction=0x0b, frequency=100_000, initial=0x08)
        def exchange(frame):
            return spi_frame(gpio.exchange, frame)
        value = read_id(exchange, select_swj=args.swj, wait_retries=args.wait_retries, timeout=args.timeout)
        print(f"DPIDR=0x{value:08X}")
        return 0
    except (OSError, ValueError, RuntimeError) as exc:
        parser.exit(1, f"SWD read failed: {exc}\n")
    finally:
        gpio.close()


if __name__ == "__main__":
    sys.exit(main())
