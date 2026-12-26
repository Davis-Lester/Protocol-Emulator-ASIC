"""Additional OpenSTA path groups on a verified store_rtl/map.py output."""
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys


def analyze(folder):
    if not __debug__:
        raise RuntimeError('path checks require Python assertions')
    root = folder.resolve()
    r = json.loads((root/'result.json').read_text())
    assert r['status'] == 'PASS'
    sta = Path(next(c['args'][0] for c in r['commands'] if c['log']=='sta.log'))
    env = dict(os.environ, LD_LIBRARY_PATH=str(sta.parents[1]/'lib/x86_64-linux-gnu'),
               TCL_LIBRARY=str(sta.parents[1]/'share/tcltk/tcl8.6'))
    assert hashlib.sha256(sta.read_bytes()).hexdigest() == r['sta'][0]
    report = {}
    for name in r['variants']:
        for file in (name+'.v',name+'.tcl','target.lib','engine_io.sdc'):
            assert r['hashes'][file] == hashlib.sha256((root/file).read_bytes()).hexdigest()
        net = (root/(name+'.v')).read_text()
        regs = dict(re.findall(r'sg13cmos5l_dfrbpq_1 (\w+) \(.*?\.Q\(([^)]+)\)',net,re.S))
        tcl = (root/(name+'.tcl')).read_text().split('puts PATH_')[0]
        for a,b in [('byte_cursor','tx_shift'), ('store_size','byte_cursor'),
                    ('store_owner','tx_shift'), ('pc','byte_cursor'), ('store_owner','host.tx_bits')]:
            start,end = ([k for k,v in regs.items() if x+'[' in v.replace(' ','')] for x in (a,b))
            if start and end:
                tcl += f'puts PATH_{a}_{b}\nreport_checks -from [get_cells {{'+' '.join(start)
                tcl += '}] -to [get_cells {'+' '.join(end)+'}] -path_delay max -digits 6\n'
        (root/(name+'-extra.tcl')).write_text(tcl+'puts DONE\nexit\n')
        cmd = [str(sta),'-no_init','-exit',name+'-extra.tcl']
        proc = subprocess.run(cmd,cwd=root,env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=90)
        (root/(name+'-extra.log')).write_bytes(proc.stdout)
        out = proc.stdout.decode()
        assert proc.returncode == 0 and 'DONE' in out and 'Error:' not in out
        paths = {x.splitlines()[0]:re.findall(r'([-\d.]+) +slack',x) for x in out.split('PATH_')[1:]}
        assert len(paths)==(2 if name in ('main','off') else 5) and all(paths.values())
        report[name] = dict(cmd=cmd,exit=proc.returncode,paths=paths)
        print(name,paths,flush=True)
    (root/'extra.json').write_text(json.dumps(report,indent=2))


if __name__ == '__main__':
    analyze(Path(sys.argv[1]))
