"""Generate compact model traces. Each run encodes a stable countdown."""
from experiments.minimal_delay.verify import CASES, compare, period
from experiments.minimal_delay.model import Minimal, image, reverse, compile_image
from pathlib import Path


def generate(path):
    total = 0
    with Path(path).open('w') as f:
        def emit(*values):
            print(' '.join(format(v, 'x') for v in values), file=f)

        def replay(words, data, writes, limit, expected=None):
            nonlocal total
            e = Minimal()
            e.load_program(words)
            if data:
                e.write_tx_burst(data)
            e.start()
            emit(1, len(words), len(data), int.from_bytes(data,'big'), 0,0,0,0,0,0)
            for w in words:
                emit(2,w,0,0,0,0,0,0,0,0)
            t = 0
            edges = []
            previous = 1
            while t < limit:
                packet = writes.pop(t,b'')
                if packet:
                    e.write_tx_burst(packet)
                r = e.tick(255)
                assert not r.fault
                level = (r.uio_out | ~r.uio_oe) & 1
                if level != previous:
                    edges.append((t, level))
                    previous = level
                left = e._remaining or 0
                # Leave final tick for the model to update the PC.
                count = min(max(1, left), min(writes, default=limit)-t)
                emit(3, count, int.from_bytes(packet,'big') | (bool(packet)<<24), e.pc, e.tx_shift,
                     e.rx_shift, left, r.uio_out, r.uio_oe, int(r.running))
                if count > 1:
                    assert r.word >> 20 in (3, 9)
                    e.cycle += count-1
                    e._remaining -= count-1
                t += count
                if not r.running:
                    break
            assert t == limit and not writes
            if expected is not None:
                assert edges == expected
            total += t
            print(len(words), 'words', t, 'cycles', len(edges), 'edges')

        for k, values in [('sent', CASES['sent'] + [i*0x111111 for i in range(16)]),
                          ('nec', CASES['nec']), ('nec',[0,255,255,0])]:
            stats, edges = compare(k,values)
            writes = {}
            if k == 'sent':
                data = values[0].to_bytes(3,'big')
                t = 2850
                for prev, v in zip(values,values[1:]):
                    writes[t+20000] = v.to_bytes(3,'big')
                    t += period(prev)
            else:
                data = bytes(map(reverse,values))
            replay(image(k),data,writes,stats['cycles'],edges)
        # Every byte, with differing low immediate bits and maximum/zero delays.
        for v in range(256):
            d = 65535 if v == 255 else v % 9
            replay(compile_image(f'LOAD_TX {v}\nFOLD {d}\nHALT'),b'',{},3+(v>>7)*d)
    return total
