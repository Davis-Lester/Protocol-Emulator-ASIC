"""Create a checksum-verified portable source bundle from a clean checkout."""
import hashlib
import io
from pathlib import Path
import subprocess
import tarfile

root = Path(__file__).resolve().parents[2]
def git(*args):
    return subprocess.check_output(["git",*args],cwd=root)
if git("status","--porcelain").strip():
    raise SystemExit("Commit source changes before packaging")
revision = git("rev-parse","HEAD").decode().strip()
prefix = "kv260-autonomous-stress-src"
payload = {name: (root / name).read_bytes() for name in git("ls-files","-z").decode().split("\0") if name}
# Transport shell scripts as LF text even when Windows checkout conversion is enabled.
for name in payload:
    if name.endswith((".sh", ".py", ".tcl")):
        payload[name] = payload[name].replace(b"\r\n",b"\n")
payload["SOURCE_REVISION"] = (revision + "\n").encode()
manifest = "".join(hashlib.sha256(data).hexdigest()+"  "+name+"\n" for name,data in sorted(payload.items()))
payload["BUNDLE_SHA256SUMS"] = manifest.encode()
output = root / "runs" / (prefix + ".tar.gz")
output.parent.mkdir(exist_ok=True)
with tarfile.open(output,"w:gz") as archive:
    for name,data in sorted(payload.items()):
        entry = tarfile.TarInfo(prefix+"/"+name)
        entry.size = len(data)
        entry.mode = 0o755 if name.endswith(".sh") else 0o644
        archive.addfile(entry,io.BytesIO(data))
with tarfile.open(output) as archive:
    for name,data in payload.items():
        if archive.extractfile(prefix+"/"+name).read() != data:
            raise RuntimeError("Bundle mismatch: "+name)
digest = hashlib.sha256(output.read_bytes()).hexdigest()
with Path(str(output)+".sha256").open("w",encoding="ascii",newline="\n") as stream:
    stream.write(digest+"  "+output.name+"\n")
print("Verified",len(payload),"source files at",revision)
print(output)
print("SHA256",digest)
