"""Emit the board application's microcode arrays from the production sources."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from tools.assembler import assemble

from tools.swd import dpidr_program

def emit(name, words):
    print("static constexpr uint32_t " + name + "[] = {")
    for word in words:
        print(f"    0x{word:06x},")
    print("};")

for name in ("uart_fifo_tx", "uart_rx", "uart_inverted_5n1_tx"):
    emit(name, assemble((ROOT / "programs" / (name + ".asm")).read_text(encoding="ascii")))
emit("swj_read", dpidr_program(select_swj=True))
emit("swd_read", dpidr_program())
emit("fifo_echo", assemble(Path(__file__).with_name("fifo_echo.asm").read_text(encoding="ascii")))
