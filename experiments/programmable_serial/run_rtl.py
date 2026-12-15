"""Run packed serial RTL or functional gate-level verification with Verilator."""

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
    mode.add_argument("--timed-rx-pins", action="store_true", help="run the timed RX portion of the board regression")
    mode.add_argument("--packet-pins", action="store_true", help="run the shared official packet pin case")
    parser.add_argument("--gate-netlist", type=Path, help="routed functional Verilog netlist")
    parser.add_argument("--pdk-root", type=Path, help="directory containing the pinned ihp-sg13cmos5l tree")
    parser.add_argument("--gate-models", type=Path,
                        help="alternative functional Verilog cell models, such as a Yosys Liberty export")
    args = parser.parse_args()
    root = args.verilator_root.resolve()
    suffix = ".exe" if os.name == "nt" else ""
    verilator = root / "bin" / f"verilator_bin{suffix}"
    compiler = shutil.which(args.compiler)
    include = root / "include"
    sources = sorted(p for p in (ROOT / "src").glob("*.v") if p.name != "project.v")
    board_test = args.legacy or args.packed_pins or args.timed_rx_pins or args.packet_pins
    if args.gate_netlist:
        if not board_test or not args.pdk_root:
            parser.error("--gate-netlist requires --pdk-root and a pin regression")
        pdk = args.pdk_root.resolve() / "ihp-sg13cmos5l" / "libs.ref"
        stdcell = pdk / "sg13cmos5l_stdcell" / "verilog"
        if args.gate_models:
            sources = [args.gate_models.resolve()]
        else:
            sources = [*sorted(stdcell.glob("sg13cmos5l_udp.v")), stdcell / "sg13cmos5l_stdcell.v",
                       pdk / "sg13cmos5l_io" / "verilog" / "sg13cmos5l_io.v"]
        sources.append(args.gate_netlist.resolve())
        for source in sources:
            if not source.is_file():
                parser.error(f"missing gate-level source {source}")
    elif args.pdk_root or args.gate_models:
        parser.error("--pdk-root and --gate-models require --gate-netlist")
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
        "input_sha256": {(p.relative_to(ROOT) if p.is_relative_to(ROOT) else p).as_posix():
                         hashlib.sha256(p.read_bytes()).hexdigest()
                         for p in inputs},
        "pdk": str(args.pdk_root.resolve()) if args.gate_netlist else "Behavioral RTL, no PDK cells",
        "simulation": "two-state functional gate-level" if args.gate_netlist else "behavioral RTL",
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
            if args.timed_rx_pins:
                options.append("-DTIMED_RX_PIN_ONLY")
            if args.packet_pins:
                options.append("-DPACKET_PIN_ONLY")
            if args.gate_netlist:
                options += ["-DGL_TEST", "-DFUNCTIONAL", "-DSIM"]
        else:
            cycles = make_vectors(directory / "cycles.txt")
            record["cycles"] = cycles
            record["vectors_sha256"] = hashlib.sha256((directory / "cycles.txt").read_bytes()).hexdigest()
            options = ["-Wno-TIMESCALEMOD"]
            top = "packed_serial_tb"
        run([verilator, "--version"], "verilator.log")
        run([compiler, "--version"], "compiler.log")
        if args.gate_netlist:
            # Use short local paths for the Windows simulator and keep the
            # original source hashes in the run record.
            gate_sources = directory / "gate_sources"
            gate_sources.mkdir()
            for index, source in enumerate(sources):
                shutil.copyfile(source, gate_sources / f"{index}_{source.name}")
            sources = sorted(gate_sources.glob("*.v"))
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
        if args.packet_pins:
            if "PACKET REPLY PIN CHECKS PASSED" not in output or "ENGINE FAIL:" in output:
                raise RuntimeError(output[-3000:])
            print("PASS: shared official packet pin regression")
        elif args.packed_pins:
            if "PACKED SERIAL PIN CHECKS PASSED" not in output or "ENGINE FAIL:" in output:
                raise RuntimeError(output[-3000:])
            print("PASS: packed serial SPI pin regression")
        elif args.timed_rx_pins:
            if "TIMED RX PIN CHECKS PASSED" not in output or "ENGINE FAIL:" in output:
                raise RuntimeError(output[-3000:])
            print("PASS: timed RX SPI pin regression")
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
