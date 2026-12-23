"""Check fresh extracted timing and match the known-good image without using prior files."""
import hashlib
import json
import math
from pathlib import Path
import sys
from build import digest


EXPECTED = {
    'normalized_gds': '7b764133f9fb37e0086a1cb33b4bec854944bab6b6f1f5c59cde209a0888fa68',
    'nl': '1e95bd78294e66bc196a89f32917cd9433026028e987239749c8a9e147f46346',
    'pnl': 'a7d95d0083b79d6996fa44a8302b3a6234804b24e4d7917b4477cc042970f374',
    'def': '6d11b965aba4fae49ff2cda1a3531597987e7ddcd0035f3fe48be827d7a37b5f',
    'lef': 'b60d9169db2f24be1f939a67e38975449265b8b24491719b5b0553e86d922537',
}


def stream_identity(path):
    """Ignore only the creation/modification times in BGNLIB and BGNSTR records."""
    data = bytearray(path.read_bytes())
    pos = 0
    while pos < len(data):
        length = int.from_bytes(data[pos:pos + 2], 'big')
        if length < 4 or pos + length > len(data):
            raise ValueError('Malformed GDS record')
        if data[pos + 2] in (1, 5) and data[pos + 3] == 2:
            if length != 28:
                raise ValueError('Unexpected GDS timestamp field')
            data[pos + 4:pos + length] = bytes(24)
        pos += length
    return hashlib.sha256(data).hexdigest()


def verify(out):
    layout = out / 'design/enabled/runs/LAYOUT'
    sta, = layout.glob('*-openroad-stapostpnr')
    metrics = json.loads((sta / 'state_out.json').read_text())['metrics']
    zero = ['timing__setup__tns', 'timing__hold__tns', 'design__max_slew_violation__count',
            'design__max_cap_violation__count', 'route__drc_errors', 'route__antenna_violation__count',
            'design__critical_disconnected_pin__count']
    if any(metrics[key] != 0 for key in zero):
        raise ValueError({key: metrics[key] for key in zero})
    result = {}
    for corner in ('slow', 'typ', 'fast'):
        directory, = sta.glob('nom_' + corner + '_*')
        for mode in ('max', 'min'):
            for metric in ('ws', 'tns'):
                report = directory / f'{metric}.{mode}.rpt'
                value = float(report.read_text().strip().split()[-1])
                if not math.isfinite(value) or value < 0 or (metric == 'tns' and value != 0):
                    raise ValueError(str(report))
                result[f'{corner}.{metric}.{mode}'] = value
    for key in ('setup', 'hold'):
        if not math.isfinite(metrics[f'timing__{key}__ws']) or metrics[f'timing__{key}__ws'] < 0:
            raise ValueError(key)
    state = json.loads(next(layout.glob('*-magic-writelef/state_out.json')).read_text())
    for view in ['nl', 'gds', 'lef', 'def', 'pnl']:
        result[view] = digest(out / Path(state[view]).relative_to('/out'))
    result['normalized_gds'] = stream_identity(out / Path(state['gds']).relative_to('/out'))
    for key, expected in EXPECTED.items():
        if result[key] != expected:
            raise ValueError(f'{key} differs from the reviewed artifact')
    (out / 'physical.json').write_text(json.dumps(result, indent=2))
    print(result)


if __name__ == '__main__':
    verify(Path(sys.argv[1]).resolve())
