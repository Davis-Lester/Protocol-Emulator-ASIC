"""Generate the packed fixture's microcode header from repository sources."""

from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from experiments.programmable_serial.images import swd_image
from tools.assembler import assemble

for name, words in (
    ("serial_reply", assemble((ROOT / "programs/serial_command_reply.asm").read_text(), isa=2)),
    ("packed_swd", swd_image()),
):
    print(f"static constexpr uint32_t {name}[] = {{")
    print("    " + ", ".join(f"0x{word:06x}" for word in words))
    print("};")
