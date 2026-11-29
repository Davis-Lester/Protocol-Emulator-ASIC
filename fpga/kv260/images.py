"""Emit the board application's two microcode arrays from the production sources."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from tools.assembler import assemble

for name in ("uart_fifo_tx", "uart_rx"):
    words = assemble((ROOT / "programs" / (name + ".asm")).read_text(encoding="ascii"))
    print("static constexpr uint32_t " + name + "[] = {")
    for word in words:
        print(f"    0x{word:06x},")
    print("};")
