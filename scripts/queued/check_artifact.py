"""Verify the reviewed queued image before any GL test consumes it."""
import json
from pathlib import Path
import sys
from build import PDK, digest
from precheck import verify_submission

if __name__ == '__main__':
    sub = Path(sys.argv[1])
    verify_submission(sub)
    netlist, = sub.glob('*.v')
    pdk = {'PDK': 'ihp-sg13cmos5l', 'PDK_VERSION': Path(PDK).name}
    (sub / 'pdk.json').write_text(json.dumps(pdk))
    Path('gl-artifact-identity.json').write_text(json.dumps(
        dict(pdk=pdk, netlist=netlist.name, sha256=digest(netlist)), indent=2))
