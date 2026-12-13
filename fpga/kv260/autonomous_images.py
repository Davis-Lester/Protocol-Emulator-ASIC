"""Emit autonomous program images for the KV260 Arm demo."""
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from tools.assembler import assemble

source = (ROOT / "programs/autonomous_uart_reply.asm").read_text()
images = {
    "echo_reply": source,
    "fixed_reply": source.replace("MOV_RX_TX", "LOAD_TX 0x5A"),
    "timeout_reply": "OUT 2,2\nOE 2,2\nGET_TIMED_RX 2000\nHALT",
    "overflow_reply": "DELAY 65535\nGET_TIMED_RX 0\nHALT",
}
for name, text in images.items():
    words = assemble(text, isa=2)
    print("static constexpr uint32_t " + name + "[] = {")
    print(",\n".join(f"    0x{word:06x}" for word in words))
    print("};")
