"""Read-only software checks for the competition guide. Run from repo root."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
from zipfile import ZipFile

from experiments.protocol_swap import replay, score
from experiments.full_crc.gl import TOP, ZIP, NET

ARCHIVES = {
    ZIP: ("51892101097", "142a12e05a88319ba3536bac69b55c3e46dbbf98"),
    "aeda5f79090600c3f36d02f354f014d5bd4af40852a0a48a9b0037ebfecec0c8":
        ("51979229600", "38cb31e6b459d493d30bfd337c1a469901118155"),
}
PROGRAMS = (
    "277e2cde583fbfd672d7591174e99f946bd5dfc437ac0d5fc8d2d24a62569922",
    "794751ef1f79c163ca4f8fd66320bfdacac75534e2b4242d271bb86fbdaeb411",
    "42497a795fd456b59456e3eb0c9dd45d96796d473b23f58b17f59212c259c6f8",
)
TRACE = "93094d6028e38ebd80db1a0433bca337626e31a82b20a0d353ba6c8624a80548"
VECTORS = "1ca21d33f08f0c150781b81990c854800def2064d0cce411f8fc358bf37ef502"


def check(args):
    manifest = (replay.root / "scripts/store_inputs.json").read_text().encode()
    assert sha256(manifest).hexdigest() == "7e923eaa9b9b6164ddb777f5872eafa8de89ae6dc8b798a160dc17230ecae284"
    files = json.loads(manifest)
    assert len(files) == 11
    for name, expected in files.items():
        data = (replay.root / name).read_bytes().replace(b"\r\n", b"\n")
        assert sha256(data).hexdigest() == expected, name
    assert list(map(len, replay.images)) == [64, 29, 47, 64]
    for image, expected in zip(replay.images, PROGRAMS + PROGRAMS[:1], strict=True):
        packed = b"".join(word.to_bytes(3, "big") for word in image)
        assert sha256(packed).hexdigest() == expected
        print(len(image), "words", expected)
    rows = replay.vectors()
    assert sum(row.startswith("0 ") for row in rows) == 267
    assert sha256(("\r\n".join(rows)+"\r\n").encode()).hexdigest() == VECTORS
    print("PASS 11 hardware inputs, 204 words, 267 host commands")
    if args.archive:
        digest = sha256(args.archive.read_bytes()).hexdigest()
        assert digest in ARCHIVES, "unrecognized submission ZIP"
        run, commit = ARCHIVES[digest]
        with ZipFile(args.archive) as archive:
            source = json.loads(archive.read("tt_submission/commit_id.json"))
            assert source["commit"] == commit and source["workflow_url"].endswith("/" + run)
            for name, expected in files.items():
                assert sha256(archive.read(name).replace(b"\r\n", b"\n")).hexdigest() == expected
            assert sha256(archive.read("tt_submission/" + TOP)).hexdigest() == NET
        print("PASS archived ZIP, inputs and routed Verilog", run, commit)
    for folder in args.trace:
        path = folder / "trace.txt"
        assert sha256(path.read_bytes()).hexdigest() == TRACE, path
        result = score.audit(folder)
        assert result["swaps"] == [33840, 57296, 71120]
        assert result["phases"][2]["overlap"] == 8
        assert len(result["negative_controls"]) == 6 and all(result["negative_controls"].values())
        print("PASS saved trace, model and six negative controls", path)


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Enable Python assertions")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path)
    parser.add_argument("--trace", type=Path, action="append", default=[], help="saved run directory")
    check(parser.parse_args())
