"""Read DPIDR through the two FIFO callbacks for the running swd_dpidr image."""


class SWDError(ValueError):
    """A target response did not complete a valid DPIDR read."""


def read_dpidr(write_tx, read_rx):
    """Callbacks write/read one FIFO byte over SPI, waiting for ready/valid."""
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
        raise SWDError("WAIT" if ack == 2 else "FAULT")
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
