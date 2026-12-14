"""Model-only assessment of timed RX consumption and RX-to-TX movement."""

import argparse
import hashlib
import json
from pathlib import Path
import subprocess

from experiments.programmable_serial.engine import SerialEngine
from experiments.serial_rx.study import TimedReceiver
from model.engine import Fault, HostError
from tools.assembler import assemble
from tools.isa_v2 import branch_rx

ROOT = Path(__file__).resolve().parents[2]
MOVE_RX_TX = 0xE00006


def get_timed_rx(timeout=0):
    if type(timeout) is not int or not 0 <= timeout <= 65535:
        raise ValueError("timeout must be 0-65535")
    return 0xE00002 | (timeout << 4)


class AutonomousEngine(SerialEngine):
    """Candidate instructions, with receive data visible on the next edge."""

    def reset(self):
        super().reset()
        self.receiver = TimedReceiver()
        self.receiver_enabled = False
        self.engine_owns_rx = False
        self._take_timed = False

    def configure_receiver(self, *, engine_owner, bit_ticks=174):
        self._stopped()
        self.receiver = TimedReceiver(bit_ticks)
        self.receiver_enabled = True
        self.engine_owns_rx = engine_owner

    def read_timed_rx(self):
        if self.engine_owns_rx:
            raise HostError("timed RX belongs to the engine")
        if not self.receiver.fifo:
            raise HostError("timed RX FIFO empty")
        return self.receiver.fifo.popleft()

    def stop_receiver(self):
        self.receiver_enabled = False
        self.engine_owns_rx = False
        self.receiver.reset()

    def clear(self):
        super().clear()
        self.stop_receiver()

    def _execute(self, word, pins):
        if word == MOVE_RX_TX:
            self.tx_shift = self.rx_shift
            self.pc += 1
            return True
        if word >> 20 == 14 and word & 15 == 2:
            if not self.receiver_enabled or not self.engine_owns_rx:
                self._fail(Fault.ILLEGAL_INSTRUCTION)
                return False
            if self.receiver.framing_error or self.receiver.overrun:
                self._fail(Fault.PROGRAM_TRAP, 0x81 if self.receiver.framing_error else 0x82)
                return False
            if not self._wait(bool(self.receiver.fifo), (word >> 4) & 65535, Fault.RX_TIMEOUT):
                return False
            self.rx_shift = self.receiver.fifo[0]
            self._take_timed = True
            self.pc += 1
            return True
        return super()._execute(word, pins)

    def tick(self, pins=0, **events):
        sampled = self._sync2
        self._take_timed = False
        row = super().tick(pins, **events)
        if events.get("stop"):
            self.stop_receiver()
        self.receiver.step(self.cycle, (sampled >> 2) & 1,
                           pop=self._take_timed, enable=self.receiver_enabled)
        return row


def reply_program(*, ticks=174, echo=True):
    # Local prototype encodings are deliberately separate from the public assembler.
    words = assemble(f"""OUT 2,2
OE 2,2
CLEAR_RX
CLEAR_RX
LOAD_TX 0xEE
JMP 7
LOAD_TX 0x5A
LOOP 8
OUT 2,0
DELAY {ticks - 1}
TXBIT P1,LSB
DELAY {ticks - 2}
DJNZ 10
OUT 2,2
DELAY {ticks - 3}
JMP 2
""", isa=2)
    words[2] = get_timed_rx()
    words[3] = branch_rx(6, 0xA5)
    if echo:
        words[6] = MOVE_RX_TX
    return words


def frame(value, ticks=174, good_stop=True):
    return [level for level in [0, *((value >> i) & 1 for i in range(8)), int(good_stop)]
            for _ in range(ticks)]


def workload(echo):
    engine = AutonomousEngine()
    words = reply_program(echo=echo)
    engine.load_program(words)
    engine.configure_receiver(engine_owner=True)
    engine.start()
    inputs = [0xA5, 0x11, 0xA5]
    wire = [1] * 20
    for value in inputs:
        wire += frame(value) + [1] * 260
    wire += [1] * 2400
    starts, received, replies, latencies = [], [], [], []
    expected = [(0xA5 if echo else 0x5A), 0xEE, (0xA5 if echo else 0x5A)]
    for cycle, level in enumerate(wire):
        before = len(engine.receiver.fifo)
        row = engine.tick(level << 2)
        assert not row.fault and not engine.receiver.overrun
        if len(engine.receiver.fifo) > before:
            received.append(cycle)
        if row.retired and row.pc_before == 8:
            starts.append(cycle)
            replies.append(engine.tx_shift)
            latencies.append(cycle - received[len(starts) - 1])
        if starts and cycle < starts[-1] + 1740:
            slot = (cycle - starts[-1]) // 174
            value = expected[len(starts) - 1]
            bit = [0, *((value >> i) & 1 for i in range(8)), 1][slot]
            assert row.uio_oe == 2 and row.uio_out == bit << 1, (cycle, slot)
    assert replies == expected and len(received) == 3
    assert not engine.tx_fifo and not engine.rx_fifo
    return dict(program_words=len(words), requests=inputs, replies=replies,
                completion_to_reply_start_cycles=latencies, host_fifo_operations=0)


def edge_checks():
    engine = AutonomousEngine()
    engine.load_program([get_timed_rx(3), 0])
    engine.configure_receiver(engine_owner=True)
    engine.start()
    engine.tick(4)
    engine.tick(4)
    assert not engine.fault
    engine.tick(4)
    assert engine.fault == Fault.RX_TIMEOUT and engine.uio_oe == 0
    engine = AutonomousEngine()
    engine.load_program([get_timed_rx(), 0])
    engine.configure_receiver(engine_owner=True)
    engine.start()
    try:
        engine.read_timed_rx()
    except HostError:
        pass
    else:
        raise AssertionError("host stole engine-owned RX")
    for level in [1] * 20 + frame(0x96, good_stop=False) + [1] * 200:
        engine.tick(level << 2)
    assert engine.trap_code == 0x81 and engine.uio_oe == 0
    engine.clear()
    assert not engine.receiver_enabled and not engine.receiver.fifo
    engine.configure_receiver(engine_owner=False)
    engine.receiver.fifo.append(0x53)
    assert engine.read_timed_rx() == 0x53
    engine.start()
    engine.tick(stop=True)
    assert not engine.receiver_enabled and not engine.receiver.fifo
    # No empty-FIFO bypass on the stop-sample edge.
    engine = AutonomousEngine()
    engine.load_program([get_timed_rx(), 0])
    engine.configure_receiver(engine_owner=True)
    engine.start()
    engine.receiver.state = "stop"
    engine.receiver.due = 1
    engine.receiver.word = 0x69
    engine._sync2 = 4
    engine.tick(4)
    assert engine.pc == 0 and list(engine.receiver.fifo) == [0x69]
    engine.tick(4)
    assert engine.pc == 1 and engine.rx_shift == 0x69 and not engine.receiver.fifo
    # A full FIFO can replace its consumed head with the completing frame.
    engine.stop()
    engine.configure_receiver(engine_owner=True)
    engine.start()
    engine.receiver.fifo.extend([0x11, 0x22])
    engine.receiver.state = "stop"
    engine.receiver.due = engine.cycle + 1
    engine.receiver.word = 0x33
    engine.tick(4)
    assert engine.rx_shift == 0x11 and list(engine.receiver.fifo) == [0x22, 0x33]
    assert not engine.receiver.overrun
    engine.tick(reset=True)
    assert not engine.receiver_enabled and not engine.receiver.fifo
    return ["timeout", "exclusive ownership", "framing failure", "CLEAR", "host ownership", "STOP",
            "no empty bypass", "full FIFO simultaneous pop/push", "reset"]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "runs/autonomous-rx/results.json")
    args = parser.parse_args()
    result = dict(source_commit=subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(),
                  verification="Software cycle model only", result="FAIL")
    try:
        result["echo"] = workload(True)
        result["fixed_reply"] = workload(False)
        result["edge_checks"] = edge_checks()
        result["source_sha256"] = {
            str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in [Path(__file__), ROOT / "experiments/programmable_serial/engine.py",
                      ROOT / "experiments/serial_rx/study.py", ROOT / "model/engine.py"]}
        result["result"] = "PASS"
    finally:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf8")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
