"""Check the isolated FOLD physical inputs before starting the official action."""
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def verify(root, *, storage=False):
    manifest = 'store_inputs.json' if storage else 'fold_inputs.json'
    label = 'storage + FOLD' if storage else 'FOLD'
    expected = json.loads((ROOT / 'scripts' / manifest).read_text())
    if storage:
        baseline = json.loads((ROOT / 'scripts/fold_inputs.json').read_text())
        changed = {k for k in baseline if baseline[k] != expected.get(k)}
        if expected.keys() != baseline.keys() or changed != {'src/protocol_emulator.v', 'src/protocol_core.v'}:
            raise ValueError('Storage trial must retain all other FOLD physical inputs')
    for name, checksum in expected.items():
        data = (root / name).read_bytes().replace(b'\r\n', b'\n')
        if hashlib.sha256(data).hexdigest() != checksum:
            raise ValueError(f'{label} input changed: {name}')
    print(f'PASS {len(expected)} {label} inputs, queue enabled, ASIC reset, 8x4, 20 ns')


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument('--storage', action='store_true')
    verify(ROOT, storage=parser.parse_args().storage)
