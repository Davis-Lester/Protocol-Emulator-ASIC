"""Run fractional-cycle asynchronous input sweeps against the autonomous RTL."""
import csv
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile

from tools.assembler import assemble, hex_text

ROOT = Path(__file__).resolve().parents[2]


def main():
    runs = ROOT / "runs"
    runs.mkdir(exist_ok=True)
    out = Path(tempfile.mkdtemp(prefix="autonomous-envelope-", dir=runs))
    print(out, flush=True)
    vroot = Path("C:/msys64/ucrt64/share/verilator")
    inc = vroot / "include"
    sources = [ROOT / p for p in ("src/protocol_core.v", "src/timed_rx.v",
                                 "experiments/serial_rx/envelope_top.sv")]
    host = ROOT / "experiments/serial_rx/envelope.cpp"
    program = ROOT / "programs/autonomous_uart_reply.asm"
    inputs = [*sources, host, program, Path(__file__), ROOT / "tools/assembler.py", ROOT / "tools/isa_v2.py"]
    record = dict(source_commit=subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(),
                  verification="Behavioral RTL at nominal 20 MHz, quarter-cycle input phase grid",
                  input_sha256={p.relative_to(ROOT).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
                                for p in inputs}, commands=[], result="FAIL")

    def run(log, *args):
        argv = list(map(str, args))
        proc = subprocess.run(argv, cwd=out, env=dict(os.environ, VERILATOR_ROOT=vroot.as_posix()),
                              stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        (out / log).write_bytes(proc.stdout)
        record["commands"].append(dict(argv=argv, exit_code=proc.returncode, log=log))
        if proc.returncode:
            raise RuntimeError(proc.stdout.decode(errors="replace")[-3000:])
        return proc.stdout.decode(errors="replace")

    try:
        (out / "program.hex").write_text(hex_text(assemble(program.read_text(), isa=2)), encoding="ascii")
        run("verilator.log", vroot / "bin/verilator_bin.exe", "--version")
        run("compiler.log", "g++", "--version")
        run("elaborate.log", vroot / "bin/verilator_bin.exe", "--cc",
            "--top-module", "envelope_top", "-Wno-fatal",
            *[Path(os.path.relpath(p, out)).as_posix() for p in sources])
        run("build.log", "g++", "-std=c++17", "-O1", "-DVL_TIME_CONTEXT", "-Iobj_dir", f"-I{inc}", f"-I{inc / 'vltstd'}",
            *sorted((out / "obj_dir").glob("*.cpp")), inc / "verilated.cpp", inc / "verilated_threads.cpp",
            host, "-lws2_32", "-o", out / "envelope.exe")
        log = run("simulate.log", out / "envelope.exe", "program.hex", "results.csv")
        if "PASS envelope sweep completed with recovery checks" not in log:
            raise RuntimeError("Missing completion marker")
        with (out / "results.csv").open(newline="") as stream:
            rows = list(csv.DictReader(stream))
        record["cases"] = len(rows)
        record["frames_offered"] = sum(int(row["frames"]) for row in rows)
        record["passing_cases"] = sum(row["passed"] == "1" for row in rows)
        record["limit_cases"] = sum(row["passed"] == "0" for row in rows)
        record["results_csv_sha256"] = hashlib.sha256((out / "results.csv").read_bytes()).hexdigest()
        record["recovery_checks"] = record["limit_cases"]
        record["result"] = "PASS"
        print(log)
    finally:
        (out / "result.json").write_text(json.dumps(record, indent=2) + "\n", encoding="utf8")


if __name__ == "__main__":
    main()
