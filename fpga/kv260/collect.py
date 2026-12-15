"""Package an existing Vivado build without launching tools or modifying it."""
import argparse
import hashlib
import json
from pathlib import Path
import tarfile

parser = argparse.ArgumentParser()
parser.add_argument("build", type=Path)
parser.add_argument("--output", type=Path, default=Path.home() / "kv260-job-1798-build.tar.gz")
parser.add_argument("--job", type=int, default=1798, help="Scheduler job associated with the build")
args = parser.parse_args()
build = args.build.resolve()
output = args.output.resolve()
required = ["protocol_demo", "protocol_demo.bin", "build.log", "SHA256SUMS"]
for name in required:
    if not (build / name).is_file():
        parser.error(f"Missing {build / name}")
original = (build / "SHA256SUMS").read_text()
for line in original.splitlines():
    digest, name = line.split(maxsplit=1)
    path = (build / name.lstrip("*")).resolve()
    try:
        path.relative_to(build)
    except ValueError:
        parser.error("Build manifest references a file outside build")
    if hashlib.sha256(path.read_bytes()).hexdigest() != digest:
        parser.error(f"Build hash mismatch for {path}")
suffixes = {".rpt", ".log", ".jou", ".bit", ".bin", ".hwh", ".xdc"}
files = sorted(p for p in build.rglob("*") if p.is_file()
               and p.resolve() != output
               and (p.suffix in suffixes or p.name in required
                    or p.name in {"exit-status.txt", "executable.txt", "uart_images.hpp", "packed_images.hpp", "autonomous_images.hpp", "stress_images.hpp", "packet_images.hpp", "packet_vectors.vh", "packet_cases.json", "SOURCE_REVISION", "BUNDLE_SHA256SUMS"}))
manifest = {str(p.relative_to(build)): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in files}
metadata = {"build_directory": str(build), "files": manifest,
            "job": args.job,
            "provenance": "Job association requires comparison with the submitted headnode files."}
import io
with tarfile.open(output, "w:gz") as archive:
    for path in files:
        archive.add(path, arcname="build/" + str(path.relative_to(build)), recursive=False)
    data = json.dumps(metadata, indent=2).encode()
    entry = tarfile.TarInfo("collection.json")
    entry.size = len(data)
    archive.addfile(entry, io.BytesIO(data))
with tarfile.open(output) as archive:
    for name, digest in manifest.items():
        if hashlib.sha256(archive.extractfile("build/" + name).read()).hexdigest() != digest:
            raise RuntimeError(f"Archive verification failed for {name}")
print(f"Verified {len(files)} files in {output}")
print("SHA256 " + hashlib.sha256(output.read_bytes()).hexdigest())
