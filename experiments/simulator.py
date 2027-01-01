"""Run a SystemVerilog bench through the experiment's own logging/timeout hook."""
from hashlib import sha256
from pathlib import Path
import os
import re


class Simulator:
    def __init__(self, run, report, top, sources, *, functional=False):
        self.run = run
        self.top = top
        self.backend = os.environ.get("PE_SIM", "icarus")
        report["driver_sha256"] = sha256(Path(__file__).read_bytes()).hexdigest()
        report["simulator"] = self.backend
        sources = list(map(str, sources))
        defines = ["SIM", "FUNCTIONAL"] if functional else []
        if self.backend == "icarus":
            report["version"] = run("version", "iverilog", "-V")
            report["runtime"] = run("runtime", "vvp", "-V")
            log = run("compile", "iverilog", "-g2012", "-s", top,
                      "-o", "bench.vvp", *("-D" + d for d in defines), *sources)
            if log.strip():
                raise RuntimeError("Unexpected Icarus diagnostics: " + log[-1500:])
        elif self.backend == "questa":
            report["version"] = run("version", "vsim", "-version")
            run("library", "vlib", "work")
            log = run("compile", "vlog", "-sv", *("+define+" + d for d in defines), *sources)
            if "Errors: 0, Warnings: 0" not in log:
                raise RuntimeError(log[-1500:])
        else:
            raise ValueError("PE_SIM must be icarus or questa")

    def simulate(self, label="sim", *, allow_gate_warnings=False):
        if self.backend == "icarus":
            log = self.run(label, "vvp", "bench.vvp")
            check_icarus(log)
        else:
            log = self.run(label, "vsim", "-c", "-onfinish", "exit", "-do",
                           "onerror {quit -code 1}; run -all; quit -f", self.top)
            expected = "Errors: 0," if allow_gate_warnings else "Errors: 0, Warnings: 0"
            if expected not in log:
                raise RuntimeError(log[-1500:])
        return log


def check_icarus(log):
    # vvp can return zero even after a diagnostic. Benches also require a
    # run-specific PASS record and independent trace checks at each call site.
    bad = re.search(r"^.*\b(?:fatal|error|warning):.*$", log, re.I | re.M)
    if bad:
        raise RuntimeError(bad.group())
