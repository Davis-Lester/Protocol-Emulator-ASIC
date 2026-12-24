"""Two-pass assembler for the 24-bit protocol engine.

Run from the repo root: python -m tools.assembler programs/pulse.asm -o runs/pulse.hex
Only integer literals and branch labels are accepted; source is never evaluated.
"""

import argparse
from pathlib import Path
import re
import sys

from tools.queued_ops import NAMES as QUEUED_NAMES,TAG as QUEUED_TAG,BR_TAG as QUEUED_BRANCH,encode as encode_queued,decode as decode_queued
from tools.isa_v2 import SerialWord, branch_rx
from tools.tx_ops import TX_NAMES,TX_TAG,encode_tx,decode_tx
from tools.byte_ops import BYTE_NAMES, BYTE_ARGS, BYTE_TARGETS, BYTE_TAG, encode_byte, decode_byte


class AssemblyError(ValueError):
    """Invalid assembly source or machine-code image."""


# Fields: (name, shift, width, minimum). Unlisted bits are always zero.
FORMS = {
    "HALT": (0x0, ()),
    "OUT": (0x1, (("mask", 8, 8, 0), ("value", 0, 8, 0))),
    "OE": (0x2, (("mask", 8, 8, 0), ("value", 0, 8, 0))),
    "DELAY": (0x3, (("count", 0, 16, 1),)),
    "WAIT": (0x4, (("pin", 17, 3, 0), ("level", 16, 1, 0), ("count", 0, 16, 0))),
    "JMP": (0x5, (("address", 0, 6, 0),)),
    "LOOP": (0x6, (("count", 0, 8, 1),)),
    "DJNZ": (0x7, (("address", 0, 6, 0),)),
    "GET_TX": (0x8, (("count", 0, 16, 0),)),
    "TXBIT": (0x9, (("pin", 0, 3, 0), ("direction", 3, 1, 0))),
    "RXBIT": (0xA, (("pin", 0, 3, 0), ("direction", 3, 1, 0))),
    "PUT_RX": (0xB, (("count", 0, 16, 0),)),
    "LOAD_TX": (0xC, (("value", 0, 8, 0),)),
    "BRPIN": (0xD, (("pin", 7, 3, 0), ("level", 6, 1, 0), ("address", 0, 6, 0))),
    "CLEAR_RX": (0xE, ()),
    "TRAP": (0xF, (("value", 0, 8, 1),)),
}
LABEL = re.compile(r"^([A-Za-z_][A-Za-z_0-9]*):")


def _integer(token, field, labels):
    token = token.upper()
    if field == "address" and token in labels:
        return labels[token]
    if field == "pin" and re.fullmatch(r"P[0-7]", token):
        return int(token[1])
    if field == "direction" and token in ("LSB", "MSB"):
        return int(token == "MSB")
    try:
        return int(token, 0)
    except ValueError as exc:
        raise AssemblyError(f"invalid {field} {token!r} (integer or valid branch label required)") from exc


def _assemble_v2(mnemonic, args, labels, size):
    if mnemonic in QUEUED_NAMES or mnemonic=='BR_EVENT':
        need=2 if mnemonic=='BR_EVENT' else 1 if mnemonic in ('XFER_IMM','XFER_COUNT','EVENT_WAIT','EVENT_ACK','EVENT_TIMEOUT') else 0
        if len(args)!=need:raise AssemblyError('Invalid queued operand count')
        arg=_integer(args[0],'value',labels) if args else 0
        target=_integer(args[1],'address',labels) if need==2 else 0
        if need==2 and not 0<=target<size:raise AssemblyError('Queued target outside program')
        return encode_queued(mnemonic,arg,target)
    if mnemonic in TX_NAMES:
        if len(args)!=(1 if mnemonic=='TX_IMM' else 0):raise AssemblyError('Invalid TX operand count')
        return encode_tx(mnemonic,_integer(args[0],'value',labels) if args else 0)
    if mnemonic in BYTE_NAMES:
        if len(args)!=(1 if mnemonic in BYTE_ARGS else 0):
            raise AssemblyError(f"{mnemonic}: invalid operand count")
        arg=_integer(args[0],"address" if mnemonic in BYTE_TARGETS else "value",labels) if args else 0
        if mnemonic in BYTE_TARGETS and not 0<=arg<size:
            raise AssemblyError("byte/CRC target outside this program")
        return encode_byte(mnemonic,arg)
    if mnemonic == "XOR_RX_IMM":
        if len(args) != 1:
            raise AssemblyError("XOR_RX_IMM requires an eight-bit literal")
        value = _integer(args[0], "value", labels)
        if not 0 <= value <= 255:
            raise AssemblyError("value must be 0-255")
        return 0xE0003A | value << 8
    if mnemonic == "RX_DISCARD":
        if args:
            raise AssemblyError("RX_DISCARD takes no operands")
        return 0xE0001E
    if mnemonic in ("BR_TX_RX", "RX_OR", "RX_OR_IDLE"):
        if len(args) != 1:
            raise AssemblyError(f"{mnemonic} requires a branch target")
        target = _integer(args[0], "address", labels)
        if not 0 <= target < size:
            raise AssemblyError(f"branch target {target} is outside this program")
        base = 0xE0004A if mnemonic == "BR_TX_RX" else 0xE0000E | (64 if mnemonic == "RX_OR_IDLE" else 0)
        return base | target << 8
    if mnemonic == "MOV_RX_TX":
        if args:
            raise AssemblyError("MOV_RX_TX takes no operands")
        return 0xE00006
    if mnemonic == "GET_TIMED_RX":
        if len(args) != 1:
            raise AssemblyError("GET_TIMED_RX requires a timeout")
        timeout = _integer(args[0], "timeout", labels)
        if not 0 <= timeout <= 65535:
            raise AssemblyError("timeout must be 0-65535")
        return 0xE00002 | (timeout << 4)
    if mnemonic == "SERIAL":
        if len(args) != 8:
            raise AssemblyError("SERIAL requires clock, TX, RX, bits, order, mode, TX source, RX destination")
        clock, tx, rx, bits, order, mode, source, destination = args
        if order.upper() not in ("MSB", "LSB"):
            raise AssemblyError("serial order must be MSB or LSB")
        if source.upper() not in ("FIFO", "LATCH") or destination.upper() not in ("FIFO", "CAPTURE"):
            raise AssemblyError("serial TX source must be FIFO or LATCH and RX destination FIFO or CAPTURE")
        mode = _integer(mode, "mode", labels)
        if not 0 <= mode <= 3:
            raise AssemblyError("serial mode must be 0-3")
        def pin(token):
            return None if token == "-" else _integer(token, "pin", labels)

        return SerialWord(pin(clock), _integer(bits, "bits", labels), pin(tx), pin(rx),
                          order.upper() == "MSB", bool(mode & 2), bool(mode & 1),
                          destination.upper() == "CAPTURE", source.upper() == "LATCH").encode()
    if len(args) != 2:
        raise AssemblyError(f"{mnemonic} requires a comparison value and a target")
    value, address = args
    target = _integer(address, "address", labels)
    if not 0 <= target < size:
        raise AssemblyError(f"branch target {target} is outside this program")
    return branch_rx(target, _integer(value, "value", labels), parity=mnemonic == "BRPARITY")


def disassemble(words, *, isa=1):
    """Return assembly with numeric branch targets and lossless v1/v2 operands."""
    words = list(words)
    lines = []
    for word in words:
        if not 0 <= word <= 0xFFFFFF:
            raise AssemblyError(f"instruction {word} is outside 24 bits")
        opcode, operand = word >> 20, word & 0xFFFFF
        if isa==2 and word&0xF000FF in (QUEUED_TAG,QUEUED_BRANCH):
            try:name,arg,target=decode_queued(word)
            except ValueError as exc:raise AssemblyError(str(exc)) from exc
            lines.append(name+(f' {arg}, {target}' if name=='BR_EVENT' else f' {arg}' if name in ('XFER_IMM','XFER_COUNT','EVENT_WAIT','EVENT_ACK','EVENT_TIMEOUT') else ''))
        elif isa==2 and word&0xF000FF==TX_TAG:
            try:name,arg=decode_tx(word)
            except ValueError as exc:raise AssemblyError(str(exc)) from exc
            lines.append(name+(f' {arg}' if name=='TX_IMM' else ''))
        elif isa == 2 and word & 0xF000FF == BYTE_TAG:
            try:name,arg=decode_byte(word)
            except ValueError as exc:raise AssemblyError(str(exc)) from exc
            lines.append(name+(f" {arg}" if name in BYTE_ARGS else ""))
        elif isa == 2 and word & 0xFF00FF == 0xE0003A:
            lines.append(f"XOR_RX_IMM {(word >> 8) & 255}")
        elif isa == 2 and word & 0xFFC0FF == 0xE0004A:
            lines.append(f"BR_TX_RX {(word >> 8) & 63}")
        elif isa == 2 and word & 0xFFC0BF == 0xE0000E:
            lines.append(f"{'RX_OR_IDLE' if word & 64 else 'RX_OR'} {(word >> 8) & 63}")
        elif isa == 2 and word == 0xE0001E:
            lines.append("RX_DISCARD")
        elif isa == 2 and opcode == 14 and operand & 15 == 2:
            lines.append(f"GET_TIMED_RX {operand >> 4}")
        elif isa == 2 and word == 0xE00006:
            lines.append("MOV_RX_TX")
        elif isa == 2 and opcode == 14 and operand & 1:
            spec = SerialWord.decode(operand)
            tx = "-" if spec.tx is None else f"P{spec.tx}"
            rx = "-" if spec.rx is None else f"P{spec.rx}"
            mode = 2 * spec.cpol + spec.cpha
            lines.append(f"SERIAL P{spec.clock}, {tx}, {rx}, {spec.bits}, "
                         f"{'MSB' if spec.msb else 'LSB'}, {mode}, "
                         f"{'LATCH' if spec.from_latch else 'FIFO'}, "
                         f"{'CAPTURE' if spec.capture_only else 'FIFO'}")
        elif isa == 2 and opcode == 14 and operand & 7 == 4 and operand >> 18 == 0:
            mnemonic = "BRPARITY" if operand & (1 << 17) else "BRRX"
            lines.append(f"{mnemonic} {(operand >> 9) & 255}, {(operand >> 3) & 63}")
        else:
            mnemonic, fields = next((name, fields) for name, (op, fields) in FORMS.items()
                                    if op == opcode)
            args = ", ".join(str((operand >> shift) & ((1 << width) - 1))
                             for _, shift, width, _ in fields)
            lines.append(f"{mnemonic} {args}".rstrip())
    source = "\n".join(lines) + "\n"
    if assemble(source, isa=isa) != words:
        raise AssemblyError("image contains reserved bits")
    return source


def assemble(source, *, isa=1):
    """Return 1-64 encoded words; labels and mnemonics are case-insensitive."""
    if isa not in (1, 2):
        raise AssemblyError("ISA must be 1 or 2")
    labels = {}
    instructions = []
    for line_number, raw in enumerate(source.splitlines(), 1):
        text = re.split(r"[#;]", raw, maxsplit=1)[0].strip()
        while match := LABEL.match(text):
            label = match[1].upper()
            if label in labels:
                raise AssemblyError(f"line {line_number}: duplicate label {label}")
            labels[label] = len(instructions)
            text = text[match.end():].strip()
        if text:
            parts = text.split(None, 1)
            args = [s.strip() for s in parts[1].split(",")] if len(parts) == 2 else []
            instructions.append((line_number, parts[0].upper(), args))
    if not 1 <= len(instructions) <= 64:
        raise AssemblyError("program must contain 1-64 instructions")
    words = []
    for line_number, mnemonic, args in instructions:
        try:
            if isa == 2 and (mnemonic in QUEUED_NAMES or mnemonic=="BR_EVENT" or mnemonic in TX_NAMES or mnemonic in BYTE_NAMES or mnemonic in ("SERIAL", "BRRX", "BRPARITY", "GET_TIMED_RX", "MOV_RX_TX", "XOR_RX_IMM", "BR_TX_RX", "RX_OR", "RX_OR_IDLE", "RX_DISCARD")):
                words.append(_assemble_v2(mnemonic, args, labels, len(instructions)))
                continue
            if mnemonic not in FORMS:
                raise AssemblyError(f"unknown instruction {mnemonic!r}")
            opcode, fields = FORMS[mnemonic]
            if len(args) != len(fields):
                raise AssemblyError(f"{mnemonic} requires {len(fields)} comma-separated operands")
            word = opcode << 20
            for token, (name, shift, width, minimum) in zip(args, fields):
                value = _integer(token, name, labels)
                maximum = (1 << width) - 1
                if not minimum <= value <= maximum:
                    raise AssemblyError(f"{name} must be {minimum}..{maximum}, got {value}")
                if name == "address" and value >= len(instructions):
                    raise AssemblyError(f"branch target {value} is outside this program")
                word |= value << shift
            words.append(word)
        except ValueError as exc:
            raise AssemblyError(f"line {line_number}: {exc}") from exc
    return words


def hex_text(words):
    """One six-digit hexadecimal word per line, in increasing word address order."""
    return "".join(f"{word:06X}\n" for word in words)


def read_hex(path):
    words = []
    for line_number, raw in enumerate(Path(path).read_text(encoding="utf-8").splitlines(), 1):
        text = re.split(r"[#;]", raw, maxsplit=1)[0].strip()
        if not text:
            continue
        if not re.fullmatch(r"[0-9a-fA-F]{6}", text):
            raise AssemblyError(f"line {line_number}: expected one six-digit hex word")
        words.append(int(text, 16))
    if not 1 <= len(words) <= 64:
        raise AssemblyError("image must contain 1-64 words")
    return words


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("-o", "--output", type=Path)
    parser.add_argument("--format", choices=("hex", "bin"), default="hex")
    parser.add_argument("--isa", type=int, choices=(1, 2), default=1)
    parser.add_argument("--disassemble", action="store_true", help="render a hex image as assembly")
    args = parser.parse_args(argv)
    try:
        if args.disassemble:
            if args.format != "hex":
                parser.error("--disassemble requires a hex image")
            source = disassemble(read_hex(args.source), isa=args.isa)
            if args.output:
                args.output.parent.mkdir(parents=True, exist_ok=True)
                args.output.write_text(source, encoding="ascii")
            else:
                print(source, end="")
            return 0
        words = assemble(args.source.read_text(encoding="utf-8"), isa=args.isa)
        if args.output:
            args.output.parent.mkdir(parents=True, exist_ok=True)
            if args.format == "bin":
                args.output.write_bytes(b"".join(word.to_bytes(3, "big") for word in words))
            else:
                args.output.write_text(hex_text(words), encoding="ascii")
        elif args.format == "bin":
            parser.error("--format bin requires --output")
        else:
            print(hex_text(words), end="")
    except (OSError, ValueError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
