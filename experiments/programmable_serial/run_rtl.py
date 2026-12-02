"""Run and record the opt-in packed serial RTL comparison."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

from .rtl_vectors import make_vectors

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verilator-root", type=Path, required=True, help="directory containing bin/ and include/")
    parser.add_argument("--compiler", default="g++")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--legacy", action="store_true", help="run the complete board regression")
    mode.add_argument("--packed-pins", action="store_true", help="run the packed portion of the board regression")
    args = parser.parse_args()
    root = args.verilator_root.resolve()
    suffix = ".exe" if os.name == "nt" else ""
    verilator = root / "bin" / f"verilator_bin{suffix}"
    compiler = shutil.which(args.compiler)
    include = root / "include"
    sources = sorted(p for p in (ROOT / "src").glob("*.v") if p.name != "project.v")
    board_test = args.legacy or args.packed_pins
    tb = ROOT / "test" / "tb.v" if board_test else HERE / "rtl_tb.sv"
    inputs = [*sources, *sorted(HERE.glob("*.py")), tb, ROOT / "model" / "engine.py",
              ROOT / "tools" / "assembler.py", ROOT / "tools" / "isa_v2.py"]
    if board_test:
        inputs += [*sorted((ROOT / "test").glob("*.vh")), ROOT / "test" / "pulse_reference.py",
                   *sorted(p for p in (ROOT / "programs").iterdir() if p.is_file()),
                   *sorted((ROOT / "tools").glob("*.py")),
                   *sorted((ROOT / "model").glob("*.py")), ROOT / "fpga/kv260/usb_vectors.py"]
    runs = ROOT / "runs"
    runs.mkdir(exist_ok=True)
    directory = Path(tempfile.mkdtemp(prefix="packed-rtl-", dir=runs))
    record = {
        "commit": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(),
        "git_status": subprocess.check_output(["git", "status", "--short"], cwd=ROOT, text=True),
        "input_sha256": {p.relative_to(ROOT).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
                         for p in inputs},
        "pdk": "Behavioral RTL, no PDK cells",
        "commands": [],
        "result": "FAIL",
    }

    def run(argv, logfile):
        argv = [str(arg) for arg in argv]
        item = {"argv": argv, "log": logfile, "exit_code": None}
        record["commands"].append(item)
        env = {**os.environ, "VERILATOR_ROOT": root.as_posix()}
        result = subprocess.run(argv, cwd=directory, env=env, stdout=subprocess.PIPE,
                                stderr=subprocess.STDOUT, text=True, errors="replace")
        (directory / logfile).write_text(result.stdout, encoding="utf-8")
        item["exit_code"] = result.returncode
        if result.returncode:
            raise RuntimeError(result.stdout[-3500:])
        return result.stdout

    print(f"Run directory: {directory}", flush=True)
    try:
        if not verilator.is_file() or compiler is None:
            raise RuntimeError("Verilator binary or C++ compiler missing")
        if board_test:
            sys.path.insert(0, str(ROOT / "test"))
            from pulse_reference import compare, prepare

            expected = prepare(directory / "sim_build")
            top = "tb"
            options = ["-Wno-fatal", "-DQUESTA_STANDALONE", "-I" + Path(os.path.relpath(tb.parent, directory)).as_posix()]
            if args.packed_pins:
                options.append("-DPACKED_PIN_ONLY")
        else:
            cycles = make_vectors(directory / "cycles.txt")
            record["cycles"] = cycles
            record["vectors_sha256"] = hashlib.sha256((directory / "cycles.txt").read_bytes()).hexdigest()
            options = ["-Wno-TIMESCALEMOD"]
            top = "packed_serial_tb"
        run([verilator, "--version"], "verilator.log")
        run([compiler, "--version"], "compiler.log")
        verilog = [Path(os.path.relpath(source, directory)).as_posix() for source in [*sources, tb]]
        run([verilator, "--cc", "--main", "--timing", "--top-module", top, *options, *verilog],
            "elaborate.log")
        generated = [path.relative_to(directory).as_posix()
                     for path in sorted((directory / "obj_dir").glob(f"V{top}*.cpp"))]
        exe = directory / f"{top}{suffix}"
        flags = ["-lws2_32"] if os.name == "nt" else ["-pthread"]
        run([compiler, "-std=gnu++20", "-O0", "-Iobj_dir", f"-I{include}", f"-I{include / 'vltstd'}",
             "-DVL_TIME_CONTEXT", *generated, include / "verilated.cpp",
             include / "verilated_threads.cpp", include / "verilated_timing.cpp", "-o", exe, *flags],
            "build.log")
        output = run([exe], "simulate.log")
        if args.packed_pins:
            if "PACKED SERIAL PIN CHECKS PASSED" not in output or "ENGINE FAIL:" in output:
                raise RuntimeError(output[-3000:])
            print("PASS: packed serial SPI pin regression")
        elif args.legacy:
            if "ENGINE PIN CHECKS PASSED" not in output or "ENGINE FAIL:" in output:
                raise RuntimeError(output[-3000:])
            compare(directory / "sim_build", expected)
            print("PASS: default-parameter board regression and cycle comparison")
        else:
            marker = re.escape(f"PACKED SERIAL PASS: {cycles} compared cycles; SPI wire checks passed")
            if not re.search(marker, output):
                raise RuntimeError("simulator exited without the expected PASS marker")
            print(f"PASS: {cycles} compared RTL cycles and SPI wire checks")
        record["result"] = "PASS"
    except (OSError, RuntimeError, ValueError, AssertionError) as exc:
        record["error"] = str(exc)
        print(f"FAIL: {exc}")
    finally:
        (directory / "result.json").write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
    return int(record["result"] != "PASS")


if __name__ == "__main__":
    raise SystemExit(main())
