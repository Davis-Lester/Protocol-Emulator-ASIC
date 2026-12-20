from pathlib import Path
import os

import cocotb
from cocotb.triggers import RisingEdge, with_timeout

from pulse_reference import compare, prepare


@cocotb.test()
async def test_engine_pins(dut):
    build = Path("sim_build")
    expected = prepare(build)
    shard = os.environ.get("GL_SHARD")
    if shard is not None:
        shard = int(shard)
        if shard in range(12,17):
            lines = (build / "usb_hid_trace.txt").read_text().splitlines(True)
            groups=[]
            for line in lines:
                if int(line.split()[0],16) & (1<<24): groups.append([])
                groups[-1].append(line)
            assert len(groups)==5
            (build / "usb_hid_trace.txt").write_text("".join(groups[shard-12]))
    dut._log.info("Starting GL shard %s", shard if shard is not None else "full")
    dut.start_tests.value = 1
    await with_timeout(RisingEdge(dut.tests_done), 240, "ms")
    if shard is None:
        compare(build, expected)
    elif shard==0:
        compare(build, expected, ("pulse","uart","fifo"))
    elif shard==3:
        compare(build, expected, ("jtag",))
    elif shard==6:
        compare(build, expected, ("swd",))
