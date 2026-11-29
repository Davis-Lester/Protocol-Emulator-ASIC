"""Build the SWJ-DP image and read DPIDR through SPI FIFO callbacks."""

from pathlib import Path

from tools.assembler import assemble, hex_text


def dpidr_program(*, select_swj=False):
    """Assemble the direct or SWJ-selecting single-drop DPIDR image."""
    programs = Path(__file__).resolve().parents[1] / "programs"
    source = (programs / "swd_dpidr.asm").read_text()
    if not select_swj:
        return assemble(source)
    hook = "; @SWJ_SELECT@"
    if source.count(hook) != 1:
        raise ValueError("Expected one SWJ insertion point after SWD pin initialization")
    return assemble(source.replace(hook, (programs / "swj_select.asm.in").read_text()))


def swj_program():
    return dpidr_program(select_swj=True)


def swj_select_tokens():
    """One FIFO byte per selection bit, in SWCLK sampling order (ADIv5 B5.2)."""
    return bytes((0xE79E >> bit) & 1 for bit in range(16))


class SWDError(ValueError):
    """A target response did not complete a valid DPIDR read."""


class SWDWait(SWDError):
    """The target explicitly requested another attempt."""


def read_dpidr(write_tx, read_rx, *, select_swj=False):
    """Wait for ready/valid in each callback. Use select_swj with the SWJ image."""
    if select_swj:
        for bit in swj_select_tokens():
            write_tx(bit)

    def read_bits(width):
        value = 0
        for i in range(width):
            write_tx(1)
            bit = read_rx()
            if bit not in (0, 1):
                raise SWDError(f"Invalid engine sample {bit!r}")
            value |= bit << i
        return value

    ack = read_bits(3)
    if ack in (2, 4):
        write_tx(0)
        if ack == 2:
            raise SWDWait("WAIT")
        raise SWDError("FAULT")
    # A malformed ACK may mask an OK. Keep the line released for a possible
    # data phase before reclaiming it. A fresh START issues a new line reset.
    data = read_bits(32)
    parity = read_bits(1)
    write_tx(0)
    if ack != 1:
        raise SWDError(f"Invalid ACK {ack:#05b}")
    if parity != (data.bit_count() & 1):
        raise SWDError("DPIDR parity error")
    return data


if __name__ == "__main__":
    print(hex_text(swj_program()), end="")
