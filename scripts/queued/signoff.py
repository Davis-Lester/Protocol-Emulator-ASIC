"""Finish the reviewed layout with Magic DRC and cell-level Netgen LVS."""
import json
from pathlib import Path
import sys
from build import CONFIG, FLOW, run
from precheck import package
from verify import verify


def check(directory):
    metrics = json.loads((directory / 'final/metrics.json').read_text())
    keys = ['magic__drc_error__count', 'magic__illegal_overlap__count']
    keys += [f'design__lvs_{item}__count' for item in (
        'error', 'device_difference', 'net_difference', 'property_fail',
        'unmatched_device', 'unmatched_net', 'unmatched_pin')]
    for key in keys:
        if metrics[key] != 0:
            raise ValueError(f'{key} = {metrics[key]}')
    log, = directory.glob('*-netgen-lvs/netgen-lvs.log')
    if 'Circuits match uniquely.' not in log.read_text(errors='replace'):
        raise ValueError('Missing Netgen unique-match evidence')
    print('PASS', {key: metrics[key] for key in keys})


if __name__ == '__main__':
    out = Path(sys.argv[1]).resolve()
    verify(out)
    runs = out / 'design/enabled/runs'
    state, = (runs / 'LAYOUT').glob('*-magic-writelef/state_out.json')
    run(out, 'signoff', FLOW + ['--with-initial-state', '/out/' + state.relative_to(out).as_posix(),
        '--from', 'Magic.DRC', '--run-tag', 'SIGNOFF', CONFIG], 120)
    check(runs / 'SIGNOFF')
    package(out)
