"""Runnable images for the opt-in serial engine, built from v1 and trial words."""

from tools.assembler import assemble

from .engine import SerialWord, branch_rx

CLOCK = 3
SWD_WAIT = 0x22
SWD_INVALID_ACK = 0x23
SWD_FAULT = 0x24
SWD_BAD_PARITY = 0x25


def serial(bits, **kwargs):
    return SerialWord(CLOCK, bits, **kwargs).encode()


def v1(instruction):
    return assemble(instruction)[0]


def spi_image(mode):
    if mode not in range(4):
        raise ValueError("SPI mode must be 0–3")
    idle = (mode >> 1) << CLOCK
    words = [v1(f"OUT 0x0b, {idle | 1}"), v1("OE 0x0b, 0x0b")]
    frame = len(words)
    return words + [
        v1("GET_TX 0"), v1("OUT 1, 0"),
        serial(8, tx=1, rx=2, msb=True, cpol=bool(mode & 2), cpha=bool(mode & 1),
               from_latch=True, capture_only=True),
        v1("DELAY 8"), v1("OUT 1, 1"), v1("PUT_RX 0"), v1("JMP 0") | frame,
    ]


def jtag_image(width):
    """Run one LSB-first DR scan from Run-Test/Idle with fixed navigation."""
    if not 1 <= width <= 32:
        raise ValueError("the example supports 1–32 scan bits")
    words = [v1("OUT 0x0b, 1"), v1("OE 0x0b, 0x0b")]
    for tms in (1, 0, 0):
        words += [v1(f"OUT 1, {tms}"), serial(1, tx=1, from_latch=True)]
    remaining = width - 1
    while remaining:
        chunk = min(remaining, 8)
        words.append(serial(chunk, tx=1, rx=2))
        remaining -= chunk
    # The last data bit is a separate clock with TMS high. It remains a scan bit.
    words += [v1("OUT 1, 1"), serial(1, tx=1, rx=2)]
    for tms in (1, 0):
        words += [v1(f"OUT 1, {tms}"), serial(1, tx=1, from_latch=True)]
    return [*words, v1("HALT")]


def repeat_transfer(words, count, transfer):
    """Use the existing v1 loop counter for a run of identical transfers."""
    target = len(words) + 1
    words.extend((v1(f"LOOP {count}"), transfer, 0x700000 | target))


def swd_image():
    """Direct one-attempt SWD read. All ACK and parity decisions run locally."""
    rx = dict(rx=2, capture_only=True)
    tx = dict(tx=2, from_latch=True)
    words = [v1("OUT 12, 4"), v1("OE 12, 12"), v1("LOAD_TX 0xff")]
    repeat_transfer(words, 7, serial(8, **tx))  # 56 line-reset clocks.
    words += [
        v1("LOAD_TX 0"), serial(2, **tx), v1("LOAD_TX 0xa5"), serial(8, **tx),
        v1("OE 4, 0"), serial(1, **rx), serial(3, **rx),
    ]

    def return_bus(trap=None):
        return [
            serial(1, **rx), v1("OUT 4, 0"), v1("OE 4, 4"), v1("LOAD_TX 0"),
            serial(8, **tx), v1("HALT" if trap is None else f"TRAP {trap}"),
        ]

    ack_branches = len(words)
    words += [0] * 3
    # A malformed ACK might hide OK. Leave SWDIO released for 33 clocks.
    repeat_transfer(words, 4, serial(8, **rx))
    words += [serial(1, **rx)] + return_bus(SWD_INVALID_ACK)
    ok = len(words)
    words.append(v1("CLEAR_RX"))
    repeat_transfer(words, 4, serial(8, rx=2))
    words.append(serial(1, **rx))
    parity_branch = len(words)
    words += [0] + return_bus()
    bad_parity = len(words)
    words += return_bus(SWD_BAD_PARITY)
    wait = len(words)
    words += return_bus(SWD_WAIT)
    fault = len(words)
    words += return_bus(SWD_FAULT)
    words[ack_branches:ack_branches + 3] = [
        branch_rx(ok, 1), branch_rx(wait, 2), branch_rx(fault, 4),
    ]
    words[parity_branch] = branch_rx(bad_parity, 1, parity=True)
    return words
