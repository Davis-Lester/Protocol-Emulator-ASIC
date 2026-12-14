"""Simulate the board executable and fixture with native Windows Verilator."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[2]

def main():
    (ROOT / "runs").mkdir(exist_ok=True)
    out = Path(tempfile.mkdtemp(prefix="kv260-stress-", dir=ROOT / "runs"))
    print(out, flush=True)
    vroot = Path("C:/msys64/ucrt64/share/verilator")
    inc = vroot / "include"
    sources = sorted((ROOT / "src").glob("*.v")) + [ROOT / "fpga/kv260/kv260_stress.v"]
    inputs = sources + [p for p in (ROOT / "fpga/kv260").glob("*") if p.is_file()] + [ROOT / "programs/autonomous_uart_reply.asm", ROOT / "tools/assembler.py", ROOT / "tools/isa_v2.py"]
    record = dict(source_commit=subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT,text=True).strip(),
                  input_sha256={p.relative_to(ROOT).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest() for p in inputs},
                  commands=[], result="FAIL")
    def run(log, *args):
        argv = list(map(str,args))
        proc = subprocess.run(argv,cwd=out,env=dict(os.environ,VERILATOR_ROOT=vroot.as_posix()),
                              stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
        (out / log).write_bytes(proc.stdout)
        record["commands"].append(dict(argv=argv,exit_code=proc.returncode,log=log))
        if proc.returncode: raise RuntimeError(proc.stdout.decode(errors="replace")[-4000:])
        return proc.stdout.decode(errors="replace")
    try:
        (out / "stress_images.hpp").write_text(run("images.log","python",ROOT / "fpga/kv260/stress_images.py"),encoding="ascii")
        run("verilator.log",vroot / "bin/verilator_bin.exe","--version")
        run("compiler.log","g++","--version")
        run("elaborate.log",vroot / "bin/verilator_bin.exe","--cc","--top-module","kv260_stress","-Wno-fatal",
            *[Path(os.path.relpath(p,out)).as_posix() for p in sources])
        run("build.log","g++","-std=c++17","-O2","-DVL_TIME_CONTEXT","-DKV260_STRESS","-I.","-Iobj_dir",
            f"-I{inc}",f"-I{inc / 'vltstd'}",*sorted((out / "obj_dir").glob("*.cpp")),
            inc / "verilated.cpp",inc / "verilated_threads.cpp",ROOT / "fpga/kv260/sim_main.cpp",
            ROOT / "fpga/kv260/stress_demo.cpp","-lws2_32","-o",out / "stress.exe")
        log = run("simulate.log",out / "stress.exe")
        count = sum(line.startswith("PASS stress scenario=") for line in log.splitlines())
        if count != 21 or "PASS KV260 autonomous RX stress and recovery" not in log:
            raise RuntimeError("Missing stress acceptance markers")
        record.update(result="PASS",cases=count,verification="Behavioral board fixture and real host executable; no Vivado or physical board run")
        print(log)
    finally:
        (out / "result.json").write_text(json.dumps(record,indent=2)+"\n")

if __name__ == "__main__": main()

