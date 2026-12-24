"""Apply the verified physical edits only to the matching mapped design."""
import json
import shutil
import sys
from pathlib import Path
from build import CONFIG, FLOW, PDK, digest, run


def route(out):
    base, = (out / 'design/enabled/runs/BASE').glob('*-openroad-resizertimingpostgrt')
    state = json.loads((base / 'state_out.json').read_text())
    if digest(next(base.glob('*.nl.v'))) != 'fa7fda7d2e8a2f6532b19f3017381f39b07cc023a7bd76f7da5553121e0fe10c':
        raise ValueError('Unexpected mapped baseline. Review placement and named connections before applying ECO.')
    shutil.copyfile(next(base.glob('*.odb')), out / 'base.odb')
    run(out, 'eco-step', ['openroad', '-exit', '-no_splash', '-python', '/recipe/buffer.py'], 5)
    current = '/out/changed.odb'
    for phase in ['buffer', 'local', 'gain', 'full']:
        folder = out / phase
        folder.mkdir()
        corner, io = ('slow_1p08V_125C', 'slow_1p08V_3p0V_125C') if phase == 'gain' else ('typ_1p20V_25C', 'typ_1p2V_3p3V_25C')
        lib = PDK + '/ihp-sg13cmos5l/libs.ref/sg13cmos5l_'
        libs = f'nom_{corner} {lib}stdcell/lib/sg13cmos5l_stdcell_{corner}.lib {lib}io/lib/sg13cmos5l_io_{io}.lib'
        env = (base / '_env.tcl').read_text()
        for key, value in dict(_PNR_EXCLUDED_CELLS='', CURRENT_ODB=current, _SDC_IN=state['sdc'],
                               STEP_DIR='/out/' + phase, _LIB_CORNER_0=libs).items():
            env += f'\nset ::env({key}) "{value}"\n'
        (out / 'route-env.tcl').write_text(env, newline='\n')
        script = 'source /recipe/read.tcl\n'
        if phase == 'buffer':
            script += 'source $::env(SCRIPTS_DIR)/openroad/common/grt.tcl\nwrite_db /out/buffer/final.odb\nexit\n'
        else:
            script += f'source /recipe/{phase}.tcl\n'
        (folder / 'run.tcl').write_text(script, newline='\n')
        run(out, phase + '-route', ['openroad', '-exit', '-no_splash', '-threads', '1',
                                   f'/out/{phase}/run.tcl'], 15)
        current = f'/out/{phase}/final.odb'
        if not (folder / 'final.odb').is_file():
            raise RuntimeError(phase)
    if digest(out / 'full/final.nl.v') != 'fd53e762c257227ad3ce9a43ec60e3654d0f803badfd8bb61c30ce9656a11dbf':
        raise ValueError('Sizing differs from the SAT-proved netlist')
    if digest(out / 'full/final.def') != '53218597d5aaf57bb3c5eb5a0f81e7d6a769a8d85546f9942d811515ae51e00c':
        raise ValueError('Placement or routing differs from the verified DEF')
    for key, ext in [('nl','nl.v'), ('pnl','pnl.v'), ('odb','odb'), ('def','def'), ('sdc','sdc')]:
        state[key] = '/out/full/final.' + ext
    state.pop('sdf', None)
    (out / 'start.json').write_text(json.dumps(state, indent=2))
    run(out, 'layout', FLOW + ['--from', 'OpenROAD.STAMidPNR-3', '--to', 'Magic.WriteLEF',
        '--with-initial-state', '/out/start.json', '--run-tag', 'LAYOUT', CONFIG], 210)


if __name__ == '__main__':
    route(Path(sys.argv[1]).resolve())
