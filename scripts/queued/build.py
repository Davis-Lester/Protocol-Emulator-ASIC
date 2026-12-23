"""Build the queue candidate in a fresh output directory using the pinned Docker image."""
import hashlib
import os
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
IMAGE = 'ghcr.io/librelane/librelane@sha256:d90af780ed57005a767946aeb1f354a19c93097cfa09f31c09140146cf096701'
PDK = '/pdk/ciel/ihp-sg13/versions/e73adb4045731ddec21634146d536380057f6a26'
FLOW = ['librelane', '--manual-pdk', '--pdk-root', PDK, '--pdk', 'ihp-sg13cmos5l',
        '--flow', 'Classic', '--jobs', '1', '--override-config', 'OPENROAD_THREADS=2']
CONFIG = '/out/design/enabled/config.json'


def pdk_mount():
    root = os.getenv('QUEUED_PDK_ROOT')
    if not root:
        return 'asic-cmos5l-e73adb4:/pdk:ro'
    version = Path(root).resolve(strict=True) / PDK.removeprefix('/pdk/')
    if not (version / 'ihp-sg13cmos5l/libs.ref/sg13cmos5l_stdcell').is_dir():
        raise ValueError(f'Missing pinned Ciel CMOS5L installation at {version}')
    return f'{Path(root).resolve()}:/pdk:ro'


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def run(out, label, args, minutes=90):
    cmd = ['docker', 'run', '--rm', '--network', 'none', '--cpus', '2', '--memory', '6g',
           '-e', 'HOME=/tmp', '-v', f'{out}:/out:rw', '-v', f'{HERE}:/recipe:ro',
           '-v', pdk_mount(), IMAGE, 'timeout', '-k', '30s',
           f'{minutes}m', *args]
    record = out / (label + '.json')
    record.write_text(json.dumps(dict(argv=cmd, exit=None), indent=2))
    with (out / (label + '.log')).open('wb') as log:
        result = subprocess.run(cmd, stdout=log, stderr=subprocess.STDOUT)
    record.write_text(json.dumps(dict(argv=cmd, exit=result.returncode), indent=2))
    result.check_returncode()


def prepare(out, template):
    template_bytes = template.read_bytes().replace(b"\r\n", b"\n")
    if hashlib.sha256(template_bytes).hexdigest() != '64b52f2150f699edc7fb500c2f486a51eca66fd91d3efb7347200bd2cf83a2ee':
        raise ValueError('wrong 8x4 DEF template')
    out.mkdir(parents=True)
    design = out / 'design'
    for folder in ['shared', 'enabled', 'assets']:
        (design / folder).mkdir(parents=True)
    (design / 'assets/tt_block_8x4_pgvdd.def').write_bytes(template_bytes)
    for name in ['config.json', 'variant_top.v']:
        (design / 'enabled' / name).write_text((HERE / name).read_text(), newline='\n')
    cfg = json.loads((HERE / 'config.json').read_text())
    names = [Path(f).name for f in cfg['VERILOG_FILES'][:-1]]
    for name in names + ['engine_io.sdc', 'pnr.sdc', 'signoff.sdc']:
        data = (ROOT / 'src' / name).read_text()
        if name == 'protocol_emulator.v':
            data = data.replace('module ' + cfg['DESIGN_NAME'] + ' #', 'module queued_candidate_impl #')
        if name == 'queued_transfer.v':
            data = data.replace("int'(pt)", "{29'd0,pt}")
        (design / 'shared' / name).write_text(data, newline='\n')
    inputs = {str(f.relative_to(out)): digest(f) for f in design.rglob('*') if f.is_file()}
    commit = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip()
    (out / 'inputs.json').write_text(json.dumps(dict(commit=commit, inputs=inputs), indent=2))


def build(out, template):
    prepare(out, template)
    run(out, 'baseline', FLOW + ['--to', 'OpenROAD.ResizerTimingPostGRT', '--run-tag', 'BASE', CONFIG])


if __name__ == '__main__':
    build(Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve())
