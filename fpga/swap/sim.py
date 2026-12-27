"""Simulate the board executable and fixture with native Windows Verilator."""
import hashlib
import json
import os
import re
import sys
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[2]

def main():
    (ROOT / "runs").mkdir(exist_ok=True)
    out = Path(tempfile.mkdtemp(prefix="kv260-packet-", dir=ROOT / "runs"))
    print(out, flush=True)
    vroot = Path("C:/msys64/ucrt64/share/verilator")
    inc = vroot / "include"
    sources = sorted((ROOT / "src").glob("*.*v")) + [ROOT / "fpga/kv260/kv260_packet.v"]
    inputs=sources+list((ROOT/'fpga/kv260').glob('*'))
    record=dict(source_commit=(ROOT/'SOURCE_REVISION').read_text().strip(),
                  input_sha256={p.relative_to(ROOT).as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for p in inputs},
                  python=sys.version, pdk="none; behavioral FPGA fixture", commands=[], result="FAIL")
    def run(log, *args):
        argv = list(map(str,args))
        proc = subprocess.run(argv,cwd=out,env=dict(os.environ,VERILATOR_ROOT=vroot.as_posix()),
                              stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
        (out / log).write_bytes(proc.stdout)
        record["commands"].append(dict(argv=argv,exit_code=proc.returncode,log=log))
        if proc.returncode: raise RuntimeError(proc.stdout.decode(errors="replace")[-4000:])
        return proc.stdout.decode(errors="replace")
    try:
        run("verilator.log",vroot / "bin/verilator_bin.exe","--version")
        run("compiler.log","g++","--version")
        run("elaborate.log",vroot / "bin/verilator_bin.exe","--cc","--top-module","kv260_packet","-I.",
            *[Path(os.path.relpath(p,out)).as_posix() for p in sources])
        # Distort transport only in the simulator. Use the same board driver.
        board = (ROOT / "fpga/kv260/sim_main.cpp").read_text()
        original = "dut.control = value; tick();"
        assert board.count(original)==1
        board = board.replace(original, """
            static unsigned word=0;
            if ((value>>16)==1 && ++word==97 && std::getenv("F4_NEGATIVE"))
                value ^= 16; // last capability bit
            dut.control=value; tick();tick();tick();
        """)
        (out/"board.cpp").write_text('#include <cstdlib>\n'+board)
        run("build.log","g++","-std=c++17","-O1","-Wall","-Wextra","-DVL_TIME_CONTEXT","-DKV260_PACKET","-I.","-Iobj_dir",
            f"-I{inc}",f"-I{inc / 'vltstd'}",*sorted((out / "obj_dir").glob("*.cpp")),
            inc / "verilated.cpp",inc / "verilated_threads.cpp","-I"+str(ROOT/"fpga/kv260"),out/"board.cpp",
            ROOT / "fpga/kv260/packet_demo.cpp","-lws2_32","-o",out / "packet.exe")
        log = run("simulate.log",out / "packet.exe")
        if "PASS KV260 single-bitstream protocol swap" not in log or "cycles=3980576" not in log:
            raise RuntimeError("incomplete validation")
        proc = subprocess.run([str(out/"packet.exe")], cwd=out, env=dict(os.environ,F4_NEGATIVE="1"),
                              stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=60)
        (out/"negative.log").write_bytes(proc.stdout)
        record["commands"].append(dict(argv=["packet.exe"],env={"F4_NEGATIVE":"1"},
                                      exit_code=proc.returncode,log="negative.log"))
        if proc.returncode!=1 or b"first_error=774" not in proc.stdout or b"FAIL: SPI reply" not in proc.stdout:
            raise RuntimeError(proc.stdout)
        record.update(result="PASS",negative="wrong capability bit rejected at 774")
        print(log)
    finally:
        (out / "result.json").write_text(json.dumps(record,indent=2)+"\n")

if __name__ == "__main__": main()
