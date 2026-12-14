"""Emit the unconditional echo program; production RTL is unchanged."""
from pathlib import Path
import sys
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from tools.assembler import assemble
source = (ROOT / "programs/autonomous_uart_reply.asm").read_text()
source = source.replace("BRRX 0xA5, echo", "JMP echo")
print("static constexpr uint32_t stress_echo[] = {")
print(",\n".join("    0x%06x" % word for word in assemble(source, isa=2)))
print("};")
