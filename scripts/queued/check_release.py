"""Stage without Docker and check the exact qualified queue inputs."""
import json
from pathlib import Path
import sys
import tempfile

from build import ROOT, digest, prepare


def check(tools):
    reference = json.loads((ROOT / "docs/legacy/results/QUEUED_RELEASE.json").read_text())
    template = tools / "tech/ihp-sg13cmos5l/def/tt_block_8x4_pgvdd.def"
    with tempfile.TemporaryDirectory() as folder:
        out = Path(folder) / "release"
        prepare(out, template)
        staged = {p.relative_to(out).as_posix(): digest(p)
                  for p in (out / "design").rglob("*") if p.is_file()}
    expected = reference["staged"]
    changed = sorted(k for k in staged.keys() | expected.keys()
                     if staged.get(k) != expected.get(k))
    if changed or digest(ROOT / "info.yaml") != reference["files"]["info.yaml"]:
        raise ValueError(f"Review changed queue inputs or info.yaml: {changed}")
    print(f"PASS: {len(staged)} staged files and info.yaml match run {reference['run']}")


if __name__ == "__main__":
    check(Path(sys.argv[1]))
