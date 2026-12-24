"""Check the isolated FOLD physical inputs before starting the official action."""
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def verify(root):
    expected = json.loads((ROOT / 'scripts/fold_inputs.json').read_text())
    for name, checksum in expected.items():
        data = (root / name).read_bytes().replace(b'\r\n', b'\n')
        if hashlib.sha256(data).hexdigest() != checksum:
            raise ValueError(f'FOLD input changed: {name}')
    print(f'PASS {len(expected)} FOLD inputs, queue enabled, ASIC reset, 8x4, 20 ns')


if __name__ == '__main__':
    verify(ROOT)
