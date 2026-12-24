"""Run the 25 functional GL shards and the same-instance queued regression."""
from pathlib import Path
import subprocess
import sys
import json
from build import ROOT, PDK, digest, run


def gates(out, questa):
    layout = out / 'design/enabled/runs/LAYOUT'
    nl, = layout.glob('*-openroad-fillinsertion/*.nl.v')
    models = out / 'models'
    models.mkdir(exist_ok=True)
    lib = PDK + '/ihp-sg13cmos5l/libs.ref/sg13cmos5l_stdcell/verilog'
    run(out, 'models-copy', ['cp', f'{lib}/sg13cmos5l_udp.v', f'{lib}/sg13cmos5l_stdcell.v',
                              '/out/models/'], 2)
    common = ['--bin', str(questa), '--queued-gl', str(nl), '--models', str(models)]
    summary = {'netlist': digest(nl), 'tests': []}
    for shard in [*range(11), *range(20, 26), *range(30, 38), None]:
        script = 'questa_reprogram.py' if shard is None else 'questa_engine.py'
        args = [] if shard is None else ['--shard', str(shard)]
        cmd = [sys.executable, str(ROOT / 'scripts' / script), *common, *args]
        result = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, timeout=1500)
        print(result.stdout, result.stderr, flush=True)
        summary['tests'].append(dict(shard=shard, argv=cmd, exit=result.returncode,
                                     output=result.stdout, error=result.stderr))
        (out / 'gates.json').write_text(json.dumps(summary, indent=2))
        result.check_returncode()
        if digest(nl) != summary['netlist']:
            raise ValueError('Netlist changed during regression')


if __name__ == '__main__':
    gates(Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve())
