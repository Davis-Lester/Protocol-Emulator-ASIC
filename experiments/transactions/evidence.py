"""Recheck saved RTL and gate pairs offline without modifying either record."""
from experiments.source_record import matches_source
import json
from pathlib import Path
import shutil
import sys
import tempfile

from . import gl, swap, demo


def verify(suite, rtl, gate):
    if not __debug__:
        raise ValueError("enable assertions")
    inputs = gl.hardware()
    cases, rows = {"main": gl.vectors, "gap": gl.generate, "swap": swap.workload}[suite]()
    text = gl.bench(suite == "gap")
    if suite == "swap":
        text = swap.adapt(text)
    assert (gate/"mapped.sv").read_text() == text
    assert gl.sha(("\n".join(rows)+"\n").encode()) == gl.VECTORS[suite]
    assert json.loads((rtl/"cases.json").read_text()) == cases
    cycles = {"main": 3887342, "gap": 509790, "swap": 270302}[suite]
    reports = []
    for folder in (rtl, gate):
        report = json.loads((folder/"report.json").read_text())
        reports.append(report)
        assert report["passed"] and report["version"].strip()
        setup = "runtime" if report.get("simulator") == "icarus" else "library"
        if folder == gate and "simulator" not in report:
            setup = "lib"  # original Questa gate records
        assert [c[0] for c in report["commands"]] == ["version", setup, "compile", "sim"]
        assert all(c[1] == 0 for c in report["commands"])
        for name, expected in report["files"].items():
            directory = folder
            if folder == rtl:
                if name in ("bench.py", "transaction_tb.sv"):
                    directory = gl.HERE
                elif name.endswith(".v"):
                    directory = gl.ROOT/"src"
                elif name.endswith(".asm"):
                    directory = gl.ROOT/"programs"
            path = directory/name
            if folder == rtl and directory != rtl and path.suffix in (".py", ".sv", ".asm"):
                assert matches_source(path, expected), name
            else:
                assert gl.digest(path) == expected, name
        assert gl.sha((folder/"bench.vec").read_text().encode()) == gl.VECTORS[suite]
        assert gl.sha((folder/"events.txt").read_text().encode()) == gl.TRACES[suite]
        log = (folder/"sim.log").read_text(errors="replace")
        assert f"PASS limits {len(rows)} rows {cycles} cycles" in log
        if report.get("simulator") == "icarus":
            from experiments.simulator import check_icarus
            check_icarus(log)
        else:
            assert "Errors: 0," in log
        assert "** Fatal:" not in log and "** Error:" not in log
    assert gl.sha((rtl/"model.txt").read_text().encode()) == gl.TRACES[suite]
    r, g = reports
    assert r["version"] == g["version"]
    assert g["suite"] == suite and g["inputs"] == inputs and g["cells"] == gl.CELLS
    assert g["archive"] == gl.ZIP and g["netlist"] == gl.digest(gate/gl.TOP) == gl.NET
    assert gl.sha(demo.packed(64)) == g["words"]
    if suite == "swap":
        demo.packed(56)
    warnings = gl.check_warnings(log, (gate/gl.TOP).read_bytes())
    out = Path(tempfile.mkdtemp(dir=gl.ROOT/"runs", prefix="verified-"+suite+"-"))
    shutil.copyfile(gate/"events.txt", out/"events.txt")
    gl.audit(out, suite, cases, g["words"])
    data = dict(suite=suite, windows=len(cases), cycles=cycles, traces=gl.TRACES[suite],
                vectors=gl.VECTORS[suite], netlist=gl.NET, archive=gl.ZIP,
                clock_load_warnings=warnings, cells=g["cells"], inputs=inputs,
                program=g["words"], versions=[r["version"].strip(), g["version"].strip()],
                reports=[gl.digest(d/"report.json") for d in (rtl, gate)])
    (out/"receipt.json").write_text(json.dumps(data, indent=2))
    print("PASS model/RTL/gate", out)


if __name__ == "__main__":
    verify(sys.argv[1], Path(sys.argv[2]), Path(sys.argv[3]))
