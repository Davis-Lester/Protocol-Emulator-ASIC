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
    sources = sorted((ROOT / "src").glob("*.v")) + [ROOT / "fpga/kv260/kv260_packet.v"]
    inputs = sources + [p for p in (ROOT / "fpga/kv260").glob("*") if p.is_file()] + [ROOT / "experiments/variable_packet/crc16_reply.asm", ROOT / "tools/byte_ops.py", ROOT / "tools/assembler.py", ROOT / "tools/isa_v2.py"]
    record = dict(source_commit=subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT,text=True).strip(),
                  input_sha256={p.relative_to(ROOT).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest() for p in inputs},
                  git_status=subprocess.check_output(["git","status","--short"],cwd=ROOT,text=True),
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
        run("images.log",sys.executable,ROOT / "fpga/kv260/packet_vectors.py",out)
        run("verilator.log",vroot / "bin/verilator_bin.exe","--version")
        run("compiler.log","g++","--version")
        run("elaborate.log",vroot / "bin/verilator_bin.exe","--cc","--top-module","kv260_packet","-Wno-fatal","-I.",
            *[Path(os.path.relpath(p,out)).as_posix() for p in sources])
        run("build.log","g++","-std=c++17","-O1","-Wall","-Wextra","-DVL_TIME_CONTEXT","-DKV260_PACKET","-I.","-Iobj_dir",
            f"-I{inc}",f"-I{inc / 'vltstd'}",*sorted((out / "obj_dir").glob("*.cpp")),
            inc / "verilated.cpp",inc / "verilated_threads.cpp",ROOT / "fpga/kv260/sim_main.cpp",
            ROOT / "fpga/kv260/packet_demo.cpp","-lws2_32","-o",out / "packet.exe")
        reset_obj = "reset_obj"
        run("reset-elaborate.log",vroot / "bin/verilator_bin.exe","--cc","--main","--timing",
            "--top-module","reset_tb","--Mdir",reset_obj,"-Wno-fatal",
            *[Path(os.path.relpath(p,out)).as_posix() for p in sources if p.name != "kv260_packet.v"],
            Path(os.path.relpath(ROOT / "fpga/kv260/reset_tb.sv",out)).as_posix())
        run("reset-build.log","g++","-std=c++20","-O0","-DVL_TIME_CONTEXT",f"-I{reset_obj}",
            f"-I{inc}",f"-I{inc / 'vltstd'}",*sorted((out / reset_obj).glob("*.cpp")),
            inc / "verilated.cpp",inc / "verilated_threads.cpp",inc / "verilated_timing.cpp",
            "-lws2_32","-o",out / "reset.exe")
        reset_log = run("reset-simulate.log",out / "reset.exe")
        if "PASS default asynchronous and FPGA synchronous reset contract" not in reset_log:
            raise RuntimeError("Reset contract marker missing")
        log = run("simulate.log",out / "packet.exe")
        rows = re.findall(r"^PASS packet scenario=(\d+).*sent=(\d+) replies=(\d+) mismatches=(\d+).*latency_cycles=(\d+)\.\.(\d+) elapsed_cycles=(\d+)",log,re.M)
        count = len(rows)
        if [int(row[0]) for row in rows] != [0,0,1,2,3,4,5,6,7,8,10,9,11,0]:
            raise RuntimeError("Wrong packet case sequence")
        if count != 14 or "PASS KV260 programmable CRC16 variable packet replies and recovery" not in log:
            raise RuntimeError("Missing packet acceptance markers")
        record.update(result="PASS",cases=count,measurements=[dict(zip(("scenario","sent","replies","mismatches","min_latency","max_latency","elapsed_cycles"),map(int,row))) for row in rows],verification="Behavioral board fixture and real host executable; no Vivado or physical board run")
        print(log)
    finally:
        (out / "result.json").write_text(json.dumps(record,indent=2)+"\n")

if __name__ == "__main__": main()
