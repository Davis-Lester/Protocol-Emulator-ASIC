# Assemble a program

[Instruction set](../docs/ARCHITECTURE.md) · [SPI commands](../docs/guides/host.md) · [Examples](../programs/README.md)

Run from the repository root. The first command creates the output directory and assembles the pulse. The last two commands show the binary format and extended instructions.

```sh
python -m tools.assembler programs/pulse.asm -o runs/pulse.hex
python -m tools.assembler programs/pulse.asm -o runs/pulse.bin --format bin
python -m tools.assembler programs/crc16_forward_spi.asm --isa 2 -o runs/bridge.hex
```

Hex files contain one six-digit word per line. Binary files contain three bytes per instruction, high byte first, with no header. The host wraps each word in a WRITE_WORD command. Select ISA 2 on the chip before uploading extended instructions. [FOLD uses a separate encoder](../docs/ARCHITECTURE.md#vary-a-pulse-with-data).

## Write a loop

```asm
OUT 0x01, 0
OE 0x01, 1
LOOP 3
again:
    OUT 1, 1
    DELAY 49
    OUT 1, 0
    DELAY 48
    DJNZ again
HALT
```

P0 goes high three times. At 50 MHz the high interval is 1 µs. The low interval between pulses is also 1 µs because the loop branch costs a clock.

Use commas between operands and `#` or `;` for comments. Pin names run from `P0` to `P7`. Decimal, `0x` hexadecimal and `0b` binary values work. Labels may point forward or backward. The assembler checks operand ranges, branch targets and the 64-word limit.

## Connect a host

[spi_host.py](spi_host.py) expects an exchange function that sends a complete frame under one chip-select assertion and returns the sampled bytes. [serial_host.py](serial_host.py) configures and loads ordinary ISA 2 programs. The [RX](timed_rx_host.py), [TX](tx_ops.py) and [SPI queue](queued_ops.py) helpers build peripheral profiles. See the [bridge setup](../docs/guides/host.md#configure-the-bridge) for a working combination.
