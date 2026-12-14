"""Generate autonomous RX differential vectors and run native Verilator."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile

from experiments.serial_rx.autonomous import AutonomousEngine, frame, get_timed_rx
from tools.assembler import assemble, disassemble

ROOT = Path(__file__).resolve().parents[2]


def vectors(path):
    rows = []
    engine = AutonomousEngine()

    def flags():
        r = engine.receiver
        return (len(r.fifo) | (int(engine.receiver_enabled) << 2)
                | (int(r.framing_error) << 3) | (int(r.overrun) << 4)
                | (int(engine.engine_owns_rx) << 5))

    def tick(pin=4, *, reset=False, op=0, size=0, data=0, response=0, action=None):
        engine.tick(pin, reset=reset, stop=op == 1)
        if action:
            action()
        values = (int(reset), pin, op, size, data, response, engine.uio_out,
                  engine.uio_oe, int(engine.running), engine.trap_code or engine.fault,
                  engine.pc, engine.rx_shift, engine.tx_shift, flags())
        rows.append(" ".join(f"{v:x}" for v in values))

    def cmd(op, size=0, data=0, *, response=0, action=None):
        tick(op=op, size=size, data=data, response=response, action=action)

    def setup(words, owner=True, timeout=0):
        tick(reset=True)
        cmd(0x0c, response=0x0002010300000000)
        cmd(0x0d, 4, 10 << 16 | 64)
        cmd(2, 1, len(words), action=lambda: engine.begin_load(len(words)))
        for word in words:
            cmd(3, 3, word, action=lambda word=word: engine.write_word(word))
        cmd(4, action=engine.commit_load)
        cmd(0x11, 1, int(owner), action=lambda: setattr(engine, "engine_owns_rx", owner))
        cmd(0x0e, 3, 174 << 8 | 0xf5,
            action=lambda: engine.configure_receiver(engine_owner=owner))

    words = assemble((ROOT / "programs/autonomous_uart_reply.asm").read_text(), isa=2)
    assert assemble(disassemble(words, isa=2), isa=2) == words
    setup(words)
    cmd(0x10, response=3 << 56)
    cmd(0x11, 0, response=2 << 56)
    cmd(0x11, 1, 2, response=4 << 56)
    cmd(6, action=engine.start)
    cmd(0x11, 1, 0, response=3 << 56)
    for value in (0xa5, 0x11, 0xa5):
        for level in [1] * 20 + frame(value) + [1] * 260:
            tick(level << 2)
    for _ in range(2300):
        tick()
    assert not engine.fault
    cmd(1)
    assert not flags()
    cmd(9, action=engine.clear)
    setup([get_timed_rx(3), 0])
    cmd(6, action=engine.start)
    for _ in range(5):
        tick()
    assert int(engine.fault) == 5
    setup([get_timed_rx(), 0], owner=False)
    cmd(6, action=engine.start)
    tick()
    assert int(engine.fault) == 1
    setup([get_timed_rx(), 0])
    cmd(6, action=engine.start)
    for level in [1] * 20 + frame(0x96, good_stop=False) + [1] * 200:
        tick(level << 2)
    assert engine.trap_code == 0x81
    # Hold execution in DELAY while three valid frames overflow the FIFO.
    setup([0x30ffff, get_timed_rx(), 0])
    cmd(6, action=engine.start)
    for value in (0x11, 0x22, 0x33):
        for level in frame(value):
            tick(level << 2)
    for _ in range(61000):
        tick()
    assert engine.trap_code == 0x82
    cmd(1)
    # Arrange START so GET and the final stop sample share the next edge.
    for queued in (0, 2):
        setup([get_timed_rx(), 0])
        for _ in range(20):
            tick()
        for value in range(queued):
            for level in frame(0x11 + value):
                tick(level << 2)
        for level in frame(0x69)[:9 * 174]:
            tick(level << 2)
        while engine.cycle < engine.receiver.due - 2:
            tick()
        cmd(6, action=engine.start)
        tick()
        if queued:
            assert engine.rx_shift == 0x11 and list(engine.receiver.fifo) == [0x12, 0x69]
        else:
            assert engine.pc == 0 and list(engine.receiver.fifo) == [0x69]
        tick()
        assert not engine.receiver.overrun
    tick(reset=True)
    path.write_text("\n".join(rows) + "\n", encoding="ascii")
    return len(rows)


def main():
    out = Path(tempfile.mkdtemp(prefix="autonomous-rtl-", dir=ROOT / "runs"))
    print(out, flush=True)
    vroot = Path("C:/msys64/ucrt64/share/verilator")
    inc = vroot / "include"
    sources = [ROOT / "src/protocol_core.v", ROOT / "src/timed_rx.v",
               ROOT / "experiments/serial_rx/autonomous_tb.sv"]
    record = dict(source_commit=subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(),
                  result="FAIL", commands=[], source_sha256={
                      p.relative_to(ROOT).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
                      for p in [*sources, Path(__file__), ROOT / "experiments/serial_rx/autonomous.py",
                                ROOT / "programs/autonomous_uart_reply.asm", ROOT / "tools/assembler.py",
                                ROOT / "tools/isa_v2.py", ROOT / "model/engine.py",
                                ROOT / "experiments/programmable_serial/engine.py",
                                ROOT / "experiments/serial_rx/study.py"]})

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
        record["cycles"] = vectors(out / "vectors.txt")
        run("verilator.log", vroot / "bin/verilator_bin.exe", "--version")
        run("compiler.log", "g++", "--version")
        run("elaborate.log", vroot / "bin/verilator_bin.exe", "--cc", "--main", "--timing",
            "--top-module", "autonomous_tb", "-Wno-fatal",
            *[Path(os.path.relpath(p, out)).as_posix() for p in sources])
        run("build.log", "g++", "-std=c++20", "-O0", "-DVL_TIME_CONTEXT", "-Iobj_dir",
            f"-I{inc}", f"-I{inc / 'vltstd'}", *sorted((out / "obj_dir").glob("*.cpp")),
            inc / "verilated.cpp", inc / "verilated_threads.cpp", inc / "verilated_timing.cpp",
            "-lws2_32", "-o", out / "tb.exe")
        text = run("simulate.log", out / "tb.exe")
        assert f"PASS autonomous RX RTL {record['cycles']} compared cycles" in text
        record["result"] = "PASS"
        print(text)
    finally:
        (out / "result.json").write_text(json.dumps(record, indent=2) + "\n")


if __name__ == "__main__":
    main()
