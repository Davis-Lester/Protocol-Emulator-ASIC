"""Same-source autonomous TX synthesis and pre-layout timing comparison."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[2]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--git', default='git')
    parser.add_argument('--yosys', required=True)
    parser.add_argument('--abc', required=True)
    parser.add_argument('--sta', required=True)
    parser.add_argument('--techmap', type=Path, required=True)
    parser.add_argument('--liberty', type=Path, required=True)
    args = parser.parse_args()
    (ROOT / 'runs').mkdir(exist_ok=True)
    out = Path(tempfile.mkdtemp(prefix='tx-synth-', dir=ROOT / 'runs'))
    print(out, flush=True)
    record = dict(result='FAIL', commands=[], variants={},
                  source_commit=subprocess.check_output([args.git, 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip(),
                  git_status=subprocess.check_output([args.git, 'status', '--short'], cwd=ROOT, text=True),
                  assumptions=dict(period_ns=20, input_delay_ns=2, output_delay_ns=2,
                                   input_slew_ns=0.1, output_load_pf=0.005,
                                   wires='no parasitics', clock='ideal', reset='false path from rst_n', undriven_memory_holes='zero'),
                  source_sha256={}, raw_run=str(out.relative_to(ROOT)),
                  pdk='CMOS5L typical Liberty; mapping and ideal-clock STA only',
                  library_provenance='sg13cmos5l_stdcell_typ_1p20V_25C.lib; IHP source 89d42ee6d2fd9b50b86a1aada6fee6673c3e6008',
                  compared_parameter='ENABLE_AUTONOMOUS_TX',
                  common_parameters=dict(ENABLE_PACKED_SERIAL=1, ENABLE_TIMED_RX=1, ENABLE_AUTONOMOUS_RX=1, ENABLE_PACKET_OPS=1, ENABLE_BYTE_OPS=1, FPGA_SYNC_RESET=0))
    def run(name, argv):
        result = subprocess.run(list(map(str, argv)), cwd=out, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        (out / name).write_bytes(result.stdout)
        record['commands'].append(dict(argv=list(map(str, argv)), exit_code=result.returncode, log=name))
        text = result.stdout.decode(errors='replace')
        if result.returncode:
            raise RuntimeError(text[-2000:])
        return text
    try:
        inputs = list(sorted((ROOT / 'src').glob('*.v'))) + [args.liberty, args.techmap, Path(__file__)]
        for path in inputs:
            record['source_sha256'][str(path.relative_to(ROOT)) if path.is_relative_to(ROOT) else str(path)] = hashlib.sha256(path.read_bytes()).hexdigest()
        for path in inputs[:-3]:
            shutil.copyfile(path, out / path.name)
        shutil.copyfile(args.liberty, out / 'target.lib')
        shutil.copyfile(args.techmap, out / 'techmap.v')
        record['tool_sha256'] = {str(Path(tool).resolve()): hashlib.sha256(Path(tool).read_bytes()).hexdigest()
                                 for tool in (args.yosys, args.abc, args.sta)}
        record['yosys'] = run('yosys-version.log', [args.yosys, '-V']).strip()
        record['sta'] = run('sta-version.log', [args.sta, '-version']).strip()
        record['abc'] = run('abc-version.log', [args.abc, '-c', 'version']).strip()
        for scope, top, sources in (
            ('core', 'protocol_core', 'protocol_core.v timed_rx.v autonomous_tx.v'),
            ('chip', 'tt_um_davis_lester_protocol_emulator', ' '.join(p.name for p in sorted((ROOT / 'src').glob('*.v')) if p.name != 'project.v'))):
            for enabled in (0, 1):
                name = f'{scope}-' + ('enabled' if enabled else 'disabled')
                print('Synthesis', name, flush=True)
                steps = [f'read_verilog {sources}',
                    f'chparam -set ENABLE_PACKED_SERIAL 1 -set ENABLE_TIMED_RX 1 -set ENABLE_AUTONOMOUS_RX 1 -set ENABLE_PACKET_OPS 1 -set ENABLE_BYTE_OPS 1 -set ENABLE_AUTONOMOUS_TX {enabled} {top}',
                    f'synth -top {top} -flatten -run begin:fine', 'memory_map', 'opt', 'setundef -undriven -zero',
                    'techmap -map techmap.v', 'opt', 'check -assert',
                    f'tee -o {name}-generic.json stat -json', 'ltp -noff', 'dffunmap',
                    'dfflibmap -liberty target.lib', f'abc -exe {args.abc} -liberty target.lib', 'opt_clean', 'read_liberty -lib target.lib',
                    'check -assert', f'tee -o {name}-mapped.json stat -json -liberty target.lib',
                    f'write_verilog -noattr -noexpr -simple-lhs {name}.v']
                (out / f'{name}.ys').write_text('\n'.join(steps) + '\n')
                log = run(f'{name}-synth.log', [args.yosys, '-Q', '-T', '-s', f'{name}.ys'])
                mapped = json.loads((out / f'{name}-mapped.json').read_text())['design']
                generic = json.loads((out / f'{name}-generic.json').read_text())['design']
                if mapped.get('area', 0) <= 0 or any(c.startswith('$') for c in mapped['num_cells_by_type']):
                    raise RuntimeError('Incomplete mapping')
                depth = re.search(r'Longest topological path .*?length=(\d+)', log)
                stats = dict(area_um2=mapped['area'], cells=mapped['num_cells'],
                             register_bits=sum(n for c,n in generic['num_cells_by_type'].items() if c.startswith(('$_DFF', '$_SDFF'))),
                             generic_logic_depth=int(depth[1]))
                timing = f'''read_liberty target.lib
read_verilog {name}.v
link_design {top}
create_clock -name clk -period 20 [get_ports clk]
set_input_delay 2 -clock clk [get_ports {{*in* ena}}]
set_output_delay 2 -clock clk [all_outputs]
set_input_transition 0.1 [get_ports {{*in* ena}}]
set_load 0.005 [all_outputs]
set_false_path -from [get_ports rst_n]
check_setup -verbose
puts OVERALL_MAX
report_checks -path_delay max -group_count 1 -digits 4
puts REG_TO_REG
report_checks -from [all_registers] -to [all_registers] -path_delay max -group_count 1 -digits 4
puts WORST_SLACK
report_worst_slack -digits 4
report_tns -digits 4
puts TIMING_COMPLETE
exit
'''
                # Core data/control inputs use different names from the chip ports.
                if scope == 'core':
                    timing = timing.replace('[get_ports {*in* ena}]', '[get_ports {pin_in request command length payload}]')
                (out / f'{name}.tcl').write_text(timing)
                sta = run(f'{name}-sta.log', [args.sta, '-exit', f'{name}.tcl'])
                if re.search(r'(^|\n)Error', sta) or 'TIMING_COMPLETE' not in sta:
                    raise RuntimeError('Timing errors, inspect ' + name + '-sta.log')
                slack = re.search(r'worst slack\s+(-?[\d.]+)', sta)
                paths = []
                for section, end in (('OVERALL_MAX', 'REG_TO_REG'), ('REG_TO_REG', 'WORST_SLACK')):
                    block = sta.split(section + '\n', 1)[1].split(end + '\n', 1)[0]
                    arrivals = re.findall(r'(?m)^\s*([\d.]+)\s+data arrival time', block)
                    if not arrivals:
                        raise RuntimeError('Missing arrival in ' + section)
                    paths.append(max(map(float, arrivals)))
                if slack is None or len(paths) != 2:
                    raise RuntimeError('Missing constrained timing paths')
                stats.update(setup_target_met=float(slack[1]) >= 0, worst_slack_ns=float(slack[1]), overall_arrival_ns=float(paths[0]), reg_to_reg_arrival_ns=float(paths[1]))
                stats['tns_ns'] = float(re.search(r'(?m)^tns\s+(-?[\d.]+)', sta)[1])
                stats['mapped_cells_by_type'] = mapped['num_cells_by_type']
                stats['synthesis_warnings'] = sorted(set(re.findall(r'(?m)^Warning:.*$', log)))
                stats['sta_warnings'] = sorted(set(re.findall(r'(?m)^Warning:.*$', sta)))
                record['variants'][name] = stats
                print(name, {k:v for k,v in stats.items() if k not in ('mapped_cells_by_type','synthesis_warnings','sta_warnings')}, flush=True)
        record['delta'] = {}
        for scope in ('core', 'chip'):
            base, trial = (record['variants'][f'{scope}-{name}'] for name in ('disabled', 'enabled'))
            record['delta'][scope] = dict(area_um2=trial['area_um2']-base['area_um2'],
                area_percent=100*(trial['area_um2']/base['area_um2']-1),
                cells=trial['cells']-base['cells'],
                register_bits=trial['register_bits']-base['register_bits'],
                worst_slack_ns=trial['worst_slack_ns']-base['worst_slack_ns'],
                reg_to_reg_arrival_ns=trial['reg_to_reg_arrival_ns']-base['reg_to_reg_arrival_ns'])
        for path in inputs:
            key=str(path.relative_to(ROOT)) if path.is_relative_to(ROOT) else str(path)
            if hashlib.sha256(path.read_bytes()).hexdigest() != record['source_sha256'][key]:
                raise RuntimeError('Input changed during experiment: '+key)
        record['result'] = 'PASS synthesis and pre-layout timing analysis'
    finally:
        (out / 'result.json').write_text(json.dumps(record, indent=2) + '\n')


if __name__ == '__main__':
    main()
