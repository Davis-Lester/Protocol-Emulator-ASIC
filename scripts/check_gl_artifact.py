"""Reject GL artifact reuse after any physical input changes."""
import hashlib,json,subprocess,sys
from pathlib import Path
root=Path(sys.argv[1])
manifest=json.loads((root/'tt_submission/commit_id.json').read_text())
pdk=json.loads((root/'tt_submission/pdk.json').read_text())
source=manifest['commit']
if len(source)!=40 or any(c not in '0123456789abcdef' for c in source):
    raise SystemExit('Invalid source commit')
subprocess.run(['git','diff','--exit-code',source,'--','src','info.yaml'],check=True)
if subprocess.check_output(['git','ls-files','--others','--exclude-standard','--','src','info.yaml'],text=True).strip():
    raise SystemExit('Untracked physical inputs')
if pdk['PDK']!='ihp-sg13cmos5l' or pdk['PDK_VERSION']!='e73adb4045731ddec21634146d536380057f6a26':
    raise SystemExit('Unexpected PDK identity')
netlists=list((root/'tt_submission').glob('*.v'))
if len(netlists)!=1: raise SystemExit('Expected one routed netlist')
record={'source':manifest,'pdk':pdk,'netlist_sha256':hashlib.sha256(netlists[0].read_bytes()).hexdigest()}
Path('gl-artifact-identity.json').write_text(json.dumps(record,indent=2)+'\n')
print(json.dumps(record))
