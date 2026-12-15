"""Software-only command/reply assessment. Run with Python 3.10+, no packages.

The public assembler and RTL are untouched. All new words are private trials.
"""
import argparse
import hashlib
import json
from pathlib import Path
import platform
import sys

from experiments.serial_rx.autonomous import AutonomousEngine, frame
from model.engine import Fault
from tools.assembler import assemble

ROOT = Path(__file__).resolve().parents[2]
TICKS = 174
TIMEOUT = 3000
LOAD_ACC_RX, XOR_ACC_RX, BR_ACC_RX = 0xE0000A, 0xE0001A, 0xE0002A
# RX_OR uses a model configuration timeout (3000), not an immediate field.
RX_OR, RX_DISCARD = 0xE0000E, 0xE0001E


class PacketEngine(AutonomousEngine):
    """Candidate accumulator plus separately assessed recoverable receive."""

    def reset(self):
        super().reset()
        self.acc = 0
        self.recovery_timeout = TIMEOUT

    def start(self):
        super().start()
        self.acc = 0

    def clear(self):
        super().clear()
        self.acc = 0

    def _execute(self, word, pins):
        if word == LOAD_ACC_RX:
            self.acc = self.rx_shift
        elif word == XOR_ACC_RX:
            self.acc ^= self.rx_shift
        elif word & 0xFFC0FF == BR_ACC_RX:
            if self.acc == self.rx_shift:
                return self._branch((word >> 8) & 63)
        elif word == RX_DISCARD:
            if not self.receiver_enabled or not self.engine_owns_rx:
                self._fail(Fault.ILLEGAL_INSTRUCTION)
                return False
            self.receiver.reset()
            self._remaining = None
        elif word & 0xFFC0BF == RX_OR:
            if not self.receiver_enabled or not self.engine_owns_rx:
                self._fail(Fault.ILLEGAL_INSTRUCTION)
                return False
            failed = self.receiver.framing_error or self.receiver.overrun
            if not failed and self.receiver.fifo:
                self.rx_shift = self.receiver.fifo[0]
                self._take_timed = True
                self._remaining = None
            else:
                if not (word & 64):
                    if self._remaining is None:
                        self._remaining = self.recovery_timeout
                    self._remaining -= 1
                if failed or (not (word & 64) and self._remaining == 0):
                    self._remaining = None
                    return self._branch((word >> 8) & 63)
                return False
        else:
            return super()._execute(word, pins)
        self.pc += 1
        return True


def compile_trial(lines):
    """Keep candidate syntax outside the public assembler; count oversize images."""
    labels, patches, translated, count = {}, {}, [], 0
    for line in lines:
        if line.endswith(':'):
            labels[line[:-1]] = count
        else:
            if line.split()[0] in ('LOAD_ACC_RX', 'XOR_ACC_RX', 'BR_ACC_RX', 'RX_OR', 'RX_OR_IDLE', 'RX_DISCARD'):
                patches[count] = line
                line = 'CLEAR_RX'
            count += 1
        translated.append(line)
    meta = dict(words=count, bytes=3*count, fits=count <= 64, labels=labels)
    source = '\n'.join(lines) + '\n'
    if count > 64:
        return None, meta, source
    words = assemble('\n'.join(translated), isa=2)
    constants = dict(LOAD_ACC_RX=LOAD_ACC_RX, XOR_ACC_RX=XOR_ACC_RX, RX_DISCARD=RX_DISCARD)
    for index, line in patches.items():
        parts = line.split()
        words[index] = constants[parts[0]] if len(parts) == 1 else (
            (BR_ACC_RX if parts[0] == 'BR_ACC_RX' else RX_OR | (64 if parts[0] == 'RX_OR_IDLE' else 0)) | labels[parts[1]] << 8)
    return words, meta, source


def program(candidate, *, transport='uart', header=0xA5, commands=(1, 2),
            payloads=(0, 255), recover=False):
    """ECHO returns payload; IDENT returns 5A. Check = command XOR payload."""
    assert not recover or (candidate and transport == 'uart')
    get = 'RX_OR recover' if recover else f'GET_TIMED_RX {TIMEOUT}'
    if transport == 'uart':
        lines = ['OUT 2,2', 'OE 2,2', 'seek:',
                 'RX_OR_IDLE recover' if recover else 'GET_TIMED_RX 0',
                 f'BRRX {header}, command', 'JMP seek', 'command:', get]
        reject = 'seek'
    else:
        get = 'SERIAL P3,-,P2,8,MSB,0,FIFO,CAPTURE'
        lines = ['OUT 11,1', 'OE 11,11', 'OUT 1,0', get]
        reject = 'reject'
    for index, command in enumerate(commands):
        lines += [f'BRRX {command}, handler{index}']
    lines += [f'JMP {reject}']
    for index, command in enumerate(commands):
        lines += [f'handler{index}:']
        if candidate:
            lines += ['LOAD_ACC_RX', get, 'XOR_ACC_RX',
                      'MOV_RX_TX' if index == 0 else 'LOAD_TX 90',
                      f'checksum{index}:', get, 'BR_ACC_RX send', f'JMP {reject}']
        else:
            lines += [get, 'MOV_RX_TX' if index == 0 else 'LOAD_TX 90']
            for j, value in enumerate(payloads):
                lines += [f'BRRX {value}, value{index}_{j}']
            lines += [f'JMP {reject}']
            for j, value in enumerate(payloads):
                lines += [f'value{index}_{j}:', f'checksum{index}_{j}:', get,
                          f'BRRX {command ^ value}, send', f'JMP {reject}']
    lines += ['send:']
    if transport == 'uart':
        lines += ['LOOP 8', 'OUT 2,0', 'DELAY 173', 'bit:', 'TXBIT P1,LSB',
                  'DELAY 172', 'DJNZ bit', 'OUT 2,2', 'DELAY 171', 'JMP seek']
        if recover:
            lines += ['recover:', 'RX_DISCARD', 'JMP seek']
    else:
        lines += ['SERIAL P3,P1,-,8,MSB,0,LATCH,FIFO', 'reject:', 'OUT 1,1', 'HALT']
    return compile_trial(lines)


def armed(candidate, words, labels, *, uart=True, engine=None):
    if engine is None:
        engine = PacketEngine() if candidate else AutonomousEngine()
    else:
        engine.stop()
        engine.clear()
    engine.load_program(words)
    if uart:
        engine.configure_receiver(engine_owner=True)
    engine.start()
    engine.checksum_pcs = {value for key, value in labels.items() if key.startswith('checksum')}
    engine.send_pc = labels['send']
    return engine


def packet(header, command, value):
    return [header, command, value, command ^ value]


def uart_episode(engine, groups, expected, *, expected_fault=0, tail=4000):
    """Independent UART pin encoder/decoder. Each group: bytes, gap, bad_stop index."""
    wire = [1] * 20
    frame_ends = []
    for values, gap, bad_stop in groups:
        for index, value in enumerate(values):
            wire.extend(frame(value, good_stop=index != bad_stop))
            frame_ends.append(len(wire))
        wire.extend([1] * gap)
    wire.extend([1] * tail)
    replies, starts, latencies, fifo_latencies, full_frame_latencies = [], [], [], [], []
    slot, due, decoded = 0, None, 0
    checksum_pop = enqueue = None
    high_water = 0
    max_complete_to_pop = 0
    enqueue_times = []
    recovered = 0
    for level in wire:
        before = len(engine.receiver.fifo)
        state_before = engine.receiver.state
        due_before = engine.receiver.due
        row = engine.tick(level << 2)
        consumed = engine._take_timed
        # Includes coincident pop/push; sample occupancy after both actions.
        completed = (state_before == 'stop' and engine.cycle == due_before and
                     not engine.receiver.framing_error)
        if completed and len(engine.receiver.fifo) == before - int(consumed) + 1:
            enqueue_times.append(engine.cycle)
            enqueue = engine.cycle
        if consumed:
            # No bypass: a newly completed frame cannot be this edge's pop.
            popped_at = enqueue_times.pop(0)
            max_complete_to_pop = max(max_complete_to_pop, engine.cycle - popped_at)
        high_water = max(high_water, len(engine.receiver.fifo))
        if row.retired and row.pc_before in engine.checksum_pcs and consumed:
            checksum_pop = engine.cycle
        if row.retired and row.word == RX_DISCARD:
            recovered += 1
            enqueue_times.clear()
        output = ((row.uio_out >> 1) & 1) if row.uio_oe & 2 else 1
        if due is None and output == 0:
            starts.append(engine.cycle)
            slot, due, decoded = 0, engine.cycle + TICKS // 2, 0
            assert checksum_pop is not None
            latencies.append(engine.cycle - checksum_pop)
            fifo_latencies.append(engine.cycle - enqueue)
            # The latest input frame started the checksum being replied to in valid traffic.
            nearest_end = next((end for end in frame_ends if end >= enqueue), None)
            if nearest_end is not None:
                full_frame_latencies.append(engine.cycle - nearest_end)
        if engine.cycle == due:
            if slot == 0:
                assert output == 0
            elif slot == 9:
                assert output == 1, 'bad TX stop'
                replies.append(decoded)
                due = None
            else:
                decoded |= output << (slot - 1)
            if due is not None:
                due += TICKS
            slot += 1
    assert replies == expected, (replies[:20], expected[:20], engine.fault)
    assert int(engine.fault) == expected_fault, (engine.fault, expected_fault)
    return dict(packets=len(groups), bytes_offered=sum(len(g[0]) for g in groups),
                replies=len(replies), cycles=len(wire), fault=int(engine.fault),
                overrun=engine.receiver.overrun, fifo_capacity=2, fifo_high_water=high_water,
                max_enqueue_to_pop_cycles=max_complete_to_pop,
                checksum_pop_to_reply_start_cycles=sorted(set(latencies)),
                checksum_enqueue_to_reply_start_cycles=sorted(set(fifo_latencies)),
                checksum_frame_end_to_reply_start_cycles=sorted(set(full_frame_latencies)),
                recovery_discards=recovered, host_operations_during_execution=0)


def spi_episode(engine, request, expected):
    """Mode-0 independent peripheral: 24 incoming bits, optional 8-bit reply."""
    bits = [(value >> bit) & 1 for value in request for bit in range(7, -1, -1)]
    bit_index, previous_clock, previous_cs = 0, 0, 1
    decoded, observed = 0, []
    checksum_edge = reply_edge = None
    for _ in range(3000):
        # The peer changes its output on falling edges, holds over rising edges.
        miso = bits[bit_index] if bit_index < len(bits) else 1
        row = engine.tick(miso << 2)
        clock, cs = (row.uio_out >> 3) & 1, row.uio_out & 1
        if row.retired and row.pc_before in engine.checksum_pcs:
            checksum_edge = engine.cycle
        if not cs and clock and not previous_clock:
            if bit_index >= len(bits):
                if reply_edge is None:
                    reply_edge = engine.cycle
                decoded = (decoded << 1) | ((row.uio_out >> 1) & 1)
                if bit_index == len(bits) + 7:
                    observed.append(decoded)
            # Increment at falling edge so MISO remains stable during sample latency.
        if not cs and not clock and previous_clock:
            bit_index += 1
        previous_clock, previous_cs = clock, cs
        if not engine.running:
            break
    assert not engine.fault and not engine.running
    assert observed == expected, (observed, expected, bit_index)
    assert not engine.rx_fifo and not engine.tx_fifo
    return dict(cycles=engine.cycle, reply=observed,
                checksum_capture_to_first_reply_sck_cycles=(reply_edge-checksum_edge if reply_edge else None),
                payload_buffer_bytes=1, host_operations_during_execution=0)


def operation_checks():
    p = PacketEngine()
    p.load_program([LOAD_ACC_RX, XOR_ACC_RX, BR_ACC_RX | 4 << 8, 0, 0])
    for left in range(256):
        for right in range(256):
            p.start()
            p.rx_shift, p.tx_shift = left, 0x96
            p.tick(4)
            assert p.acc == left and p.tx_shift == 0x96
            p.rx_shift = right
            p.tick(4)
            assert p.acc == left ^ right and p.tx_shift == 0x96 and p.rx_shift == right
            p.rx_shift = left ^ right
            p.tick(4)
            assert p.pc == 4
            p.stop()
    p.start()
    p.rx_shift = 1
    p.tick(4)
    p.rx_shift = 2
    p.tick(4)
    p.rx_shift = 0
    p.tick(4)
    assert p.pc == 3
    p.stop()
    p.clear()
    assert p.acc == 0
    p.start()
    assert p.acc == 0
    p.stop()
    p.reset()
    assert p.acc == 0
    old = AutonomousEngine()
    old.load_program([LOAD_ACC_RX, 0])
    old.start()
    old.tick(4)
    assert old.fault == Fault.ILLEGAL_INSTRUCTION
    # Follow v1 branch convention: validate target only when taken.
    p = PacketEngine()
    p.load_program([BR_ACC_RX | 63 << 8, 0])
    p.start()
    p.rx_shift = 1
    p.tick(4)
    assert p.pc == 1 and not p.fault
    p.stop()
    p.start()
    p.tick(4)
    assert p.fault == Fault.PC_RANGE and p.uio_oe == 0
    # Recoverable timeout: success wins on final permitted check, no empty bypass.
    p = PacketEngine()
    p.load_program([RX_OR | 2 << 8, 0, RX_DISCARD, 0])
    p.configure_receiver(engine_owner=True)
    p.recovery_timeout = 3
    p.start()
    p.tick(4)
    p.tick(4)
    p.receiver.fifo.append(0x69)
    p.tick(4)
    assert p.pc == 1 and p.rx_shift == 0x69 and not p.fault
    p.stop()
    p.clear()
    p.configure_receiver(engine_owner=True)
    p.start()
    for _ in range(3):
        p.tick(4)
    assert p.pc == 2 and not p.fault
    p.tick(4)
    assert not p.receiver.fifo and p.receiver_enabled and p.engine_owns_rx
    return dict(exhaustive_xor_pairs=65536, branch_and_lifecycle='PASS', timeout_priority='PASS',
                unsupported_current_decoder='PASS')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, default=ROOT/'runs/packet-assessment-reviewed')
    args = parser.parse_args()
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    record = dict(result='FAIL', model_only=True,
                  base_commit='96e3aad30317081d4dee4a3b1d3f6d0d6b6effb8',
                  python=sys.version, platform=platform.platform(), clock_hz=20_000_000,
                  uart_bit_cycles=TICKS, programs={}, cases={}, source_sha256={})
    for path in sorted(ROOT.rglob('*.py')):
        if any(part in ('runs', '__pycache__', '.git') for part in path.relative_to(ROOT).parts):
            continue
        record['source_sha256'][path.relative_to(ROOT).as_posix()] = hashlib.sha256(path.read_bytes()).hexdigest()
    def save_program(name, **kwargs):
        words, meta, source = program(**kwargs)
        record['programs'][name] = meta
        (out/(name+'.pseudo.asm')).write_text(source, encoding='utf-8')
        if words:
            (out/(name+'.hex')).write_text(''.join(f'{w:06x}\n' for w in words), encoding='utf-8')
        return words, meta
    def case(name, engine, groups, expected, **kwargs):
        record['cases'][name] = uart_episode(engine, groups, expected, **kwargs)
        print(name, record['cases'][name]['replies'], record['cases'][name]['fault'], flush=True)
    try:
        record['operation_checks'] = operation_checks()
        for candidate, header, commands, name in [(False,0xA5,(1,2),'current'),
                                                 (True,0xA5,(1,2),'xor'),
                                                 (True,0x5A,(0x11,0x22),'reloaded')]:
            words, meta = save_program(name, candidate=candidate, header=header, commands=commands)
            def arm():
                return armed(candidate, words, meta['labels'])
            values = range(256) if candidate else (0,255)
            groups, expected = [], []
            for index, command in enumerate(commands):
                for value in values:
                    groups.append((packet(header, command, value), 2500, -1))
                    expected.append(value if index == 0 else 90)
            case(name+'_valid', arm(), groups, expected)
            # All payloads and both commands, rotating the corrupted bit over 0..7.
            if candidate and name == 'xor':
                for bit in range(1):
                    groups = []
                    for command in commands:
                        for value in values:
                            damaged = packet(header, command, value)
                            damaged[3] ^= 1 << (value % 8)
                            groups.append((damaged, 0, -1))
                    case(name+f'_check_bit_{bit}', arm(), groups, [])
            groups = [([header ^ 255, commands[0], 0, commands[0]],2500,-1),
                      ([header,0x80,0,0x80],2500,-1),
                      ([header,commands[0],255,commands[0]^255^1],2500,-1),
                      (packet(header, commands[1], 255),2500,-1),
                      (packet(header, commands[0], 0),2500,-1)]
            case(name+'_reject_and_resync', arm(), groups, [90,0])
            for length in (1,2,3):
                e = arm()
                case(name+f'_truncated_{length}', e,
                     [(packet(header,commands[0],0)[:length],5000,-1)], [], expected_fault=5)
                e = armed(candidate, words, meta['labels'], engine=e)
                case(name+f'_host_rearm_{length}', e,
                     [(packet(header,commands[0],255),2500,-1)], [255])
            e = arm()
            case(name+'_bad_stop', e, [(packet(header,commands[0],0),2500,3)], [], expected_fault=7)
            assert e.trap_code == 0x81 and e.uio_oe == 0
            e = armed(candidate, words, meta['labels'], engine=e)
            case(name+'_host_rearm_framing', e, [(packet(header,commands[0],0),2500,-1)], [0])
        # Capacity is an observed template cost, not a proof of global ISA minimality.
        for commands, label in [((1,), 'one_command'), ((1,2), 'two_commands')]:
            _, meta, _ = program(False, commands=commands, payloads=range(256))
            record['programs']['enumerated_256_'+label] = meta
            record['programs']['enumeration_limit_'+label] = max(
                n for n in range(1,257) if program(False, commands=commands, payloads=range(n))[1]['fits'])
        # Payload/command corruptions over all values, plus every field/bit at a fixed packet.
        words, meta, _ = program(True)
        for field in (1,2):
            for bit in range(1):
                groups = []
                for command in (1,2):
                    for value in range(256):
                        damaged = packet(0xA5,command,value)
                        damaged[field] ^= 1 << (value % 8)
                        groups.append((damaged,0,-1))
                case(f'xor_field_{field}_bit_{bit}', armed(True,words,meta['labels']),groups,[])
        for field in (1,2,3):
            for bit in range(8):
                damaged=packet(0xA5,1,0x96)
                damaged[field]^=1<<bit
                case(f'directed_field_{field}_bit_{bit}',armed(True,words,meta['labels']),
                     [(damaged,2500,-1),(packet(0xA5,1,0),2500,-1)],[0])
        case('xor_paired_corruption_passes', armed(True,words,meta['labels']),[([0xA5,1,1,0],2500,-1)],[1])
        # Continuous full packets are slower than one-byte replies, so no turn gap is needed.
        for gap in (0,1,3):
            groups = [(packet(0xA5,1,v % 256),gap,-1) for v in range(512)]
            case(f'xor_continuous_gap_{gap}', armed(True,words,meta['labels']),groups,[v%256 for v in range(512)])
        # An open-ended shorter request stream can saturate the two-byte FIFO during TX.
        e = armed(True,words,meta['labels'])
        case('xor_pressure_noise',e,[(packet(0xA5,1,0)+[0x55]*40,0,-1)],[0])
        # Stall instruction execution for exactly three byte arrivals; demonstrates hard FIFO limit.
        for count in (2,3):
            e = AutonomousEngine()
            e.load_program(assemble('DELAY 6000\nGET_TIMED_RX 0\nJMP 1',isa=2))
            e.configure_receiver(engine_owner=True)
            e.start()
            peak=0
            for level in [1]*20 + sum((frame(v) for v in range(count)),[]) + [1]*6200:
                e.tick(level<<2)
                peak=max(peak,len(e.receiver.fifo))
            assert e.receiver.overrun == (count==3)
            assert int(e.fault) == (7 if count==3 else 0)
            record['cases'][f'fifo_stall_{count}_bytes']=dict(fifo_high_water=peak,
                fault=int(e.fault),overrun=e.receiver.overrun,stall_cycles=6000)
        # Independently assess recovery; XOR alone does not change fault behavior.
        words, meta = save_program('xor_recoverable',candidate=True,recover=True)
        for length in (1,2,3):
            e=armed(True,words,meta['labels'])
            case(f'soft_truncated_{length}',e,
                 [(packet(0xA5,1,0)[:length],5000,-1),(packet(0xA5,1,255),2500,-1)],[255])
        for bad_byte in range(4):
            e=armed(True,words,meta['labels'])
            case(f'soft_bad_stop_{bad_byte}',e,
                 [(packet(0xA5,1,0),5000,bad_byte),(packet(0xA5,2,255),2500,-1)],[90])
        # SPI reuses the same arithmetic and branching, with packed capture in place of UART GET.
        for candidate,name in [(False,'spi_current'),(True,'spi_xor')]:
            words,meta=save_program(name,candidate=candidate,transport='spi')
            values=range(256) if candidate else (0,255)
            results=[]
            for index,command in enumerate((1,2)):
                for value in values:
                    request=[command,value,command^value]
                    results.append(spi_episode(armed(candidate,words,meta['labels'],uart=False),
                                               request,[value if index==0 else 90]))
                    request[-1]^=1
                    spi_episode(armed(candidate,words,meta['labels'],uart=False),request,[])
            record['cases'][name]=dict(valid_transactions=len(results),bad_checks=len(results),
                cycles=sorted(set(r['cycles'] for r in results)),
                checksum_capture_to_first_reply_sck_cycles=sorted(set(
                    r['checksum_capture_to_first_reply_sck_cycles'] for r in results)),
                payload_buffer_bytes=1,host_operations_during_execution=0)
        record['result']='PASS'
    finally:
        (out/'result.json').write_text(json.dumps(record,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(dict(result=record['result'],cases=len(record['cases']),
                         programs={k:v for k,v in record['programs'].items()}),indent=2))


if __name__ == '__main__':
    main()
