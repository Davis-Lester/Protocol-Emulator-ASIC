"""Compare the previous core with packed serial disabled and enabled."""

import argparse
import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[2]


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--yosys", default="yosys", help="Yosys executable, including yowasp-yosys")
    parser.add_argument("--techmap", type=Path, help="explicit Yosys techmap.v for a restricted WASM runtime")
    parser.add_argument("--liberty", type=Path, help="optionally map each configuration to one Liberty library")
    parser.add_argument("--baseline", default="b6d17db", help="Git revision before the RTL experiment")
    args = parser.parse_args()
    root_runs = ROOT / "runs"
    root_runs.mkdir(exist_ok=True)
    runs = Path(tempfile.mkdtemp(prefix="packed-synth-", dir=root_runs))
    print(f"Run directory: {runs}", flush=True)
    record = {"commit": None, "baseline": None, "result": "FAIL", "commands": [], "variants": {}}

    def git(*args):
        return subprocess.check_output(["git", *args], cwd=ROOT)

    def run(argv, log):
        entry = {"argv": argv, "log": log, "exit_code": None}
        record["commands"].append(entry)
        proc = subprocess.run(argv, cwd=runs, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                              text=True, errors="replace")
        (runs / log).write_text(proc.stdout, encoding="utf-8")
        entry["exit_code"] = proc.returncode
        if proc.returncode:
            raise RuntimeError(f"Failed command, see {log}: {proc.stdout[-1200:]}")
        return proc.stdout

    try:
        record["commit"] = git("rev-parse", "HEAD").decode().strip()
        record["git_status"] = git("status", "--short").decode()
        record["baseline"] = git("rev-parse", args.baseline).decode().strip()
        (runs / "baseline.v").write_bytes(git("show", f"{record['baseline']}:src/protocol_core.v"))
        shutil.copyfile(ROOT / "src/protocol_core.v", runs / "trial.v")
        mapping = "techmap"
        inputs = [runs / "baseline.v", runs / "trial.v", Path(__file__)]
        if args.techmap:
            shutil.copyfile(args.techmap, runs / "techmap.v")
            mapping = "techmap -map techmap.v"
            inputs.append(runs / "techmap.v")
        if args.liberty:
            shutil.copyfile(args.liberty, runs / "target.lib")
            inputs.append(runs / "target.lib")
        record["input_sha256"] = {path.name: digest(path) for path in inputs}
        record["library"] = args.liberty.name if args.liberty else "Boolean primitives"

        record["yosys"] = run([args.yosys, "-V"], "version.log").strip()
        for name, src, parameter in (("baseline", "baseline.v", None),
                                     ("disabled", "trial.v", 0), ("enabled", "trial.v", 1)):
            steps = [f"read_verilog {src}"]
            if parameter is not None:
                steps.append(f"chparam -set ENABLE_PACKED_SERIAL {parameter} protocol_core")
            steps += ["synth -top protocol_core -run begin:fine", "memory_map", "opt", mapping, "opt",
                      "check -assert", f"tee -o {name}-stats.json stat -json", "ltp -noff"]
            if args.liberty:
                steps += ["dffunmap", "dfflibmap -liberty target.lib", "abc -liberty target.lib",
                          "opt_clean", f"tee -o {name}-mapped.json stat -json -liberty target.lib"]
            output = run([args.yosys, "-Q", "-T", "-p", "; ".join(steps)], f"{name}.log")
            info = json.loads((runs / f"{name}-stats.json").read_text(encoding="utf-8"))["design"]
            depth = re.search(r"Longest topological path .*?length=(\d+)", output)
            if not depth:
                raise RuntimeError(f"{name}: missing logic depth result")
            cells = info["num_cells_by_type"]
            stats = {"primitive_cells": info["num_cells"],
                     "register_bits": sum(num for kind, num in cells.items() if kind.startswith("$_DFF")),
                     "longest_combinational_path_primitives": int(depth[1]), "cells_by_type": cells}
            if args.liberty:
                mapped = json.loads((runs / f"{name}-mapped.json").read_text(encoding="utf-8"))["design"]
                mapped_types = mapped["num_cells_by_type"]
                if any(kind.startswith("$") for kind in mapped_types) or not mapped.get("area"):
                    raise RuntimeError(f"{name}: incomplete Liberty mapping")
                stats.update({"mapped_cells": mapped["num_cells"], "area_um2": mapped["area"]})
            record["variants"][name] = stats
            print(f"{name}: {stats}", flush=True)
        proof_steps = [
            "read_verilog baseline.v", "rename protocol_core gold",
            "read_verilog trial.v", "rename protocol_core gate",
            "proc", "memory_map", "opt", "async2sync", "opt_clean",
            "equiv_make gold gate equiv", "hierarchy -top equiv", "equiv_simple -short",
            "equiv_induct -seq 4", "equiv_status -assert",
        ]
        proof = run([args.yosys, "-Q", "-T", "-p", "; ".join(proof_steps)], "legacy-equivalence.log")
        if "Equivalence successfully proven!" not in proof:
            raise RuntimeError("Default v1 equivalence did not complete")
        record["default_core_equivalent"] = True
        print("PASS: default v1 core equivalence", flush=True)
        record["result"] = "PASS"
    except (OSError, RuntimeError, ValueError, KeyError) as exc:
        record["error"] = str(exc)
        print(f"FAIL: {exc}")
    finally:
        (runs / "result.json").write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
    return int(record["result"] != "PASS")


if __name__ == "__main__":
    raise SystemExit(main())
