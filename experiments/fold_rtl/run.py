"""Run the model-driven FOLD core regression using local Questa."""
import hashlib, json, subprocess, tempfile
from pathlib import Path
from .vectors import generate

root = Path(__file__).resolve().parents[2]
(root/'runs').mkdir(exist_ok=True)
out = Path(tempfile.mkdtemp(prefix='fold-rtl-',dir=root/'runs'))
print(out,flush=True)
files = [root/'src'/(s+'.v') for s in 'protocol_emulator protocol_spi protocol_core queued_transfer autonomous_tx timed_rx'.split()]
files.append(Path(__file__).with_name('fold_tb.sv').resolve())
r = dict(commit=subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip(),
         commands=[], pdk='none', status='FAIL')


def run(log,*args):
    p = subprocess.run(list(map(str,args)),cwd=out,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=300)
    (out/log).write_bytes(p.stdout)
    r['commands'].append(dict(log=log,exit=p.returncode,argv=list(map(str,args))))
    if p.returncode:
        raise RuntimeError(p.stdout[-1600:])
    return p.stdout.decode(errors='replace')


try:
    with (out/'vectors.log').open('w') as f:
        from contextlib import redirect_stdout
        with redirect_stdout(f):
            count=generate(out/'fold.vec')
    r['hashes']={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in [*files,out/'fold.vec',*Path(__file__).parent.glob('*.py')]}
    r['version']=run('version.log','vsim','-version').strip()
    run('lib.log','vlib','work')
    run('compile.log','vlog','-sv',*files)
    for flag,marker in enumerate(['PASS disabled',f'PASS enabled 259 images {count} cycles']):
        text=run(f'sim{flag}.log','vsim','-c','-do','onerror {quit -code 1}; run -all; quit -f','-onfinish','exit',f'-gENABLE={flag}','fold_tb')
        assert marker in text and 'Fatal:' not in text, text[-1500:]
        print(marker,flush=True)
    r['status']='PASS'
finally:
    (out/'result.json').write_text(json.dumps(r,indent=2))
