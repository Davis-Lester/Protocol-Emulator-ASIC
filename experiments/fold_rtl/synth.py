"""Local queue-enabled mapped comparison. Run under Linux with the pinned tools."""
import hashlib, json, os, re, shutil, subprocess, sys, tempfile
from pathlib import Path

root = Path(__file__).resolve().parents[2]
tools, lib, commit = sys.argv[1:4]
tools = Path(tools).resolve()
(root/'runs').mkdir(exist_ok=True)
reuse = len(sys.argv) == 5
out = Path(sys.argv[4]).resolve() if reuse else Path(tempfile.mkdtemp(prefix='fold-map-', dir=root/'runs'))
print(out, flush=True)
if reuse:
    previous = json.loads((out/'result.json').read_text())
    assert previous['commit'] == commit
    for file,h in previous['hashes'].items():
        assert hashlib.sha256((out/file).read_bytes()).hexdigest() == h
    replay = Path(tempfile.mkdtemp(prefix='fold-sta-', dir=root/'runs'))
    shutil.copytree(out,replay,dirs_exist_ok=True)
    out = replay
    print(out,flush=True)
env = dict(os.environ, LD_LIBRARY_PATH=str(tools/'usr/lib/x86_64-linux-gnu'),
           TCL_LIBRARY=str(tools/'usr/share/tcltk/tcl8.6'))
top = 'tt_um_davis_lester_protocol_emulator'
sources = 'protocol_emulator protocol_spi protocol_core queued_transfer autonomous_tx timed_rx'.split()
result = dict(commit=commit, inputs={}, commands=[], variants={}, status='FAIL')


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def call(log, *args):
    if reuse and log in ('off.log','on.log'):
        assert digest(out/log.replace('.log','.ys')) == previous['hashes'][log.replace('.log','.ys')]
        assert result['inputs'] == previous['inputs'] and result['yosys'] == previous['yosys']
        assert result['yosys-abc'] == previous['yosys-abc']
        for file in [*result['inputs'], 'target.lib', 'techmap.v', 'engine_io.sdc']:
            assert digest(out/file) == previous['hashes'][file]
        result['commands'].append(dict(reused=log,source=sys.argv[4]))
        return (out/log).read_text()
    p = subprocess.run(list(map(str, args)), cwd=out, env=env,
                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=240)
    (out/log).write_bytes(p.stdout)
    result['commands'].append(dict(args=list(map(str,args)), log=log, exit=p.returncode))
    if p.returncode:
        raise RuntimeError(p.stdout[-1500:])
    return p.stdout.decode(errors='replace')


try:
    assert digest(lib) == '6f3008e464f55d3813b9d1caecda3ac9d64fcc4fe850e2d36f329b57fcfc45f5'
    shutil.copyfile(lib, out/'target.lib')
    shutil.copyfile(tools/'usr/share/yosys/techmap.v', out/'techmap.v')
    shutil.copyfile(root/'src/engine_io.sdc', out/'engine_io.sdc')
    for name in sources:
        src = root/'src'/(name+'.v')
        result['inputs'][src.name] = digest(src)
        # Yosys 0.33 cast compatibility. pt is 3-bit unsigned.
        (out/src.name).write_text(src.read_text().replace("int'(pt)", "{29'd0,pt}"))
    for name, args in [('yosys',['-V']), ('yosys-abc',['-c','version']), ('sta',['-version'])]:
        path = tools/'usr/bin'/name
        result[name] = [digest(path), call(name+'.log', path, *args).strip()]
    for flag in (0, 1):
        n = ['off','on'][flag]
        print(n, flush=True)
        (out/(n+'.ys')).write_text(f"""read_verilog -sv {' '.join(s+'.v' for s in sources)}
chparam -set ENABLE_QUEUED_TRANSFER 1 -set ENABLE_FOLD {flag} {top}
hierarchy -check -top {top}
proc
synth -top {top} -flatten -run begin:fine
memory_map
opt
check -assert
techmap -map techmap.v
opt
check -assert
ltp -noff
dffunmap
dfflibmap -liberty target.lib
abc -exe {tools}/usr/bin/yosys-abc -liberty target.lib
opt_clean
read_liberty -lib target.lib
check -assert
tee -o {n}.json stat -json -liberty target.lib
write_verilog -noattr -noexpr -simple-lhs {n}.v
""")
        log = call(n+'.log', tools/'usr/bin/yosys', '-Q','-T','-s',n+'.ys')
        data = json.loads((out/(n+'.json')).read_text())['design']
        cells = data['num_cells_by_type']
        assert data['area'] > 0 and not any(k.startswith('$') for k in cells)
        netlist = (out/(n+'.v')).read_text()
        registers = dict(re.findall(r'sg13cmos5l_dfrbpq_1 (\w+) \(.*?\.Q\(([^)]+)\)', netlist, re.S))
        assert len(registers) == cells['sg13cmos5l_dfrbpq_1']
        functional = [k for k,v in registers.items() if not v.startswith('reset_pipe[')]
        assert len(functional) == len(registers)-2
        (out/(n+'.tcl')).write_text(f"""read_liberty target.lib
read_verilog {n}.v
link_design {top}
create_clock -name clk -period 20 [get_ports clk]
source engine_io.sdc
set_input_transition 0.1 [get_ports {{ui_in* uio_in* ena}}]
set_load 0.005 [get_ports {{uo_out* uio_out* uio_oe*}}]
set_false_path -from [get_ports rst_n]
puts "IO_COUNTS [llength $unused]"
check_setup -verbose
report_checks -path_delay max -digits 6
report_checks -from [all_registers] -to [all_registers] -path_delay max -digits 6
puts FUNCTIONAL
report_checks -from [get_cells {{{' '.join(functional)}}}] -to [all_registers] -path_delay max -digits 6
report_worst_slack -digits 6
report_tns -digits 6
write_sdc {n}.sdc
puts TIMING_COMPLETE
exit
""".replace('[llength $unused]', '[llength [get_ports {ui_in[0] ui_in[1] ui_in[2] uio_in* ena}]] [llength [get_ports {uo_out* uio_out* uio_oe*}]]'))
        sta = call(n+'-sta.log', tools/'usr/bin/sta','-no_init','-exit',n+'.tcl')
        assert 'IO_COUNTS 12 24' in sta and 'TIMING_COMPLETE' in sta and 'Error:' not in sta
        functional_paths = sta.split('FUNCTIONAL')[-1].split('Startpoint: ')[1:]
        setup, = [path for path in functional_paths if 'Path Group: clk\n' in path]
        endpoints = [registers[setup.split()[0]], registers[re.search(r'Endpoint: (\w+)',setup)[1]]]
        assert not any('reset_pipe' in pin for pin in endpoints)
        result['variants'][n] = dict(area=data['area'], cells=data['num_cells'],
            flops=len(registers),
            data_slack=float(re.search(r'([-\d.]+) +slack',setup)[1]),
            data_path=endpoints,
            slack=float(re.search(r'worst slack(?: max)? +([-\d.]+)',sta)[1]),
            tns=float(re.search(r'tns(?: max)? +([-\d.]+)',sta)[1]))
    assert result['variants']['on'] != result['variants']['off']
    result['status']='PASS'
finally:
    result['hashes']={p.name:digest(p) for p in out.iterdir() if p.is_file()}
    (out/'result.json').write_text(json.dumps(result,indent=2))
    print(result['variants'])
