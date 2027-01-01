"""Pin, CRC and FIFO comparisons against frozen RC1 and the wider study."""
import json
from experiments.data_timing.study import CASES, ROOT, run
from experiments.dynamic_sent.verify import period
from .model import Minimal, image, reverse


def candidate(k, values, fast=True, words=None, swap=True):
    def payload(data):
        return bytes(map(reverse, data)) if k == 'nec' and swap else data
    return run(k, 'minimal', values, fast=fast, feedback=False,
               custom=(Minimal(), image(k) if words is None else words, payload))


def compare(k, values, exact=False):
    ref, edges = run(k, 'rc1', values)
    new, observed = candidate(k, values)
    assert observed == edges and new['cycles'] == ref['cycles']
    assert new['oe'] == 1 and new['words'] <= 64
    if k == 'sent':
        assert new['reads'] == ref['reads']
    if exact:
        assert (new, observed) == candidate(k, values, fast=False)
    return new, observed


def assess(exact=False):
    saved = json.loads((ROOT.parents[1]/'docs/legacy/results/DATA_TIMING_RESULTS.json').read_text())
    report = {}
    for k in ('sent', 'nec'):
        values = CASES[k]
        for arm in ('rc1', 'proposed'):
            r, _ = run(k, arm, values, feedback=arm == 'rc1')
            assert r == {a:b for a,b in saved['profiles'][k][arm].items() if a != 'max_edge_delta'}
        report[k] = compare(k, values, exact)[0]
    # Exercise every possible byte independently in all three positions.
    margins, remainders, frames = [], set(), 0
    for pos in (0, 8, 16, None):
        values = ([v << pos for v in range(256)] if pos is not None else
                  CASES['sent'] + [((i*0x9e3779)^0x7555ab)&0xffffff for i in range(256)])
        r, edges = compare('sent', values)
        frames += len(values)
        for i in range(len(values)):
            t = edges[20*i][0]
            remainders.add((edges[20*i+18][0]-edges[20*i+16][0])//150-12)
            if i+1 < len(values):
                margins.append(t+20000-r['reads'][3*i+1])
                assert edges[20*i+20][0]-t == period(values[i])
    assert remainders == set(range(16)) and min(margins) > 0
    for v in range(256):
        compare('nec', [v, v^255, v^85, v^170])
    report.update(sent_frames=frames, nec_frames=256, crc_values=len(remainders),
                  min_refill_margin_clocks=min(margins))
    return report


if __name__ == '__main__':
    import sys
    assert __debug__
    print(json.dumps(assess('--exact' in sys.argv), indent=2))
