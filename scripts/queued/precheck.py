"""Run the Tiny Tapeout precheck against a fresh release directory."""
import json
from pathlib import Path
import shutil
import subprocess
import sys
import xml.etree.ElementTree as ET
from build import IMAGE, PDK, ROOT, digest, pdk_mount


def package(out):
    layout = out / 'design/enabled/runs/LAYOUT'
    state = json.loads(next(layout.glob('*-magic-writelef/state_out.json')).read_text())
    name = 'tt_um_davis_lester_protocol_emulator'
    sub = out / 'submission'
    sub.mkdir(exist_ok=True)
    if not (sub / 'info.yaml').exists() or digest(sub / 'info.yaml') != digest(ROOT / 'info.yaml'):
        shutil.copyfile(ROOT / 'info.yaml', sub / 'info.yaml')
    for key, ext in [('gds', 'gds'), ('lef', 'lef'), ('nl', 'v')]:
        src = out / Path(state[key]).relative_to('/out')
        target = sub / (name + '.' + ext)
        if not target.exists() or digest(target) != digest(src):
            shutil.copyfile(src, target)
    verify_submission(sub)


def verify_submission(sub):
    from verify import stream_identity, EXPECTED
    base = sub / 'tt_um_davis_lester_protocol_emulator'
    if (digest(base.with_suffix('.v')) != EXPECTED['nl']
            or stream_identity(base.with_suffix('.gds')) != EXPECTED['normalized_gds']
            or digest(base.with_suffix('.lef')) != EXPECTED['lef']
            or digest(sub / 'info.yaml') != digest(ROOT / 'info.yaml')):
        raise ValueError('Queued artifact identity mismatch')


def check(out, tools):
    revision = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=tools, text=True).strip()
    if revision != 'a329b99ef7e38e8c7953c06e2a02fb94bf67dbdd':
        raise ValueError('Unexpected tt-support-tools revision')
    subprocess.run(['git', 'diff', '--exit-code', 'HEAD', '--', 'precheck', 'tech'], cwd=tools, check=True)
    sub = out / 'submission'
    verify_submission(sub)
    reports = out / 'precheck-explicit'
    reports.mkdir()
    command = r"""set -eu
mkdir -p /lib64
ln -s $(find /nix/store -name ld-linux-x86-64.so.2 | head -1) /lib64/ld-linux-x86-64.so.2
export LD_LIBRARY_PATH=$(find /nix/store -type d -name lib | paste -sd:)
# Keep Python's shared libraries out of the native EDA processes.
for tool in klayout magic; do
    exe=$(command -v "$tool")
    echo "#!$(command -v bash)" > /tmp/$tool
    echo "unset LD_LIBRARY_PATH" >> /tmp/$tool
    if [ "$tool" = klayout ]; then
        cat >> /tmp/$tool <<'END'
case "$*" in
    *ihp-sg13cmos5l.drc*) set -- "$@" -zz -rd topcell=tt_um_davis_lester_protocol_emulator -rd run_mode=deep -rd threads=2 ;;
esac
END
    fi
    echo "exec $exe \"\$@\"" >> /tmp/$tool
    chmod +x /tmp/$tool
done
export PATH=/tmp:/tools/env/bin:$PATH
cd /tools/precheck
python precheck.py --gds /submission/""" + name + '.gds --tech ihp-sg13cmos5l'
    cmd = ['docker', 'run', '--rm', '--network', 'none', '--cpus', '2', '--memory', '6g',
           '-e', 'PDK=ihp-sg13cmos5l', '-e', 'PDK_ROOT=' + PDK,
           '-v', pdk_mount(), '-v', f'{tools}:/tools:ro',
           '-v', f'{reports}:/tools/precheck/reports:rw', '-v', f'{sub}:/submission:ro',
           IMAGE, 'timeout', '-k', '30s', '120m', 'bash', '-lc', command]
    with (reports / 'precheck.log').open('wb') as log:
        result = subprocess.run(cmd, stdout=log, stderr=subprocess.STDOUT)
    (reports / 'precheck.json').write_text(json.dumps(dict(argv=cmd, exit=result.returncode,
        revision=revision, hashes={p.name: digest(p) for p in sub.iterdir()}), indent=2))
    result.check_returncode()
    cases = ET.parse(reports / 'results.xml').findall('.//testcase')
    names = {'KLayout pin label overlapping drawing', 'KLayout SG13CMOS5L DRC',
             'KLayout zero area', 'KLayout Checks', 'Pin check', 'Boundary check',
             'Layer check', 'Cell name check', 'Analog pin check', 'Verilog syntax check'}
    if len(cases) != len(names) or {c.get('name') for c in cases} != names or any(len(c) for c in cases):
        raise RuntimeError('Inspect missing or failed precheck cases')
    print('PASS', [c.get('name') for c in cases])


if __name__ == '__main__':
    out = Path(sys.argv[1]).resolve()
    if (out / 'design').exists():
        package(out)
    check(out, Path(sys.argv[2]).resolve())
