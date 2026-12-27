"""Replay the exact protocol swap bench on the archived storage gate netlist."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import zipfile

from experiments.full_crc.gl import CELLS, NET, TOP, ZIP
from experiments.full_duplex_isa.model import encode
from .replay import here, images, root, sha, vectors
from .score import audit

TRACE = '93094d6028e38ebd80db1a0433bca337626e31a82b20a0d353ba6c8624a80548'


def mapped_bench():
    """Bind monitors to the preserved state of this exact flattened netlist."""
    text = (here/'swap_tb.sv').read_text()
    wires = []

    def bus(name, n):
        return '{' + ','.join(f'dut.\\{name}[{k}] ' for k in reversed(range(n))) + '}'

    for key, n in [('command',8), ('host.tx_bits',64), ('engine.pc',7),
                   ('engine.rx_shift',8), ('engine.word_count',7), ('engine.fault_code',8),
                   ('engine.atx_count',6), ('engine.q_pending',4), ('engine.q_completed',4),
                   ('engine.rx_count',3), ('engine.tx_count',3)]:
        alias = key.split('.')[-1]
        wires.append(f'wire [{n-1}:0] {alias} = {bus(key,n)};')
    for k in range(64):
        wires.append(f'assign memory[{k}] = ' + bus(f'engine.memory[{k}]',24) + ';')
    for signal in ('valid','running','atx_busy','q_busy'):
        wires.append(f'wire {signal} = dut.\\engine.{signal} ;')
    probes = r'''
  wire [23:0] memory [0:63];
  wire [5:0] timed_rx_flags = {dut.\engine.independent_rx.engine_owner ,
    dut.\engine.independent_rx.overrun ,dut.\engine.independent_rx.framing_error ,
    dut.\engine.independent_rx.armed ,dut.\engine.independent_rx.count[1] ,
    dut.\engine.independent_rx.count[0] };
  wire replying = ~|{dut.\host.phase[1] ,dut.\host.phase[2] ,dut.\host.phase[3] };
  reg prior_reply;
  reg [6:0] prior_pc;
  ''' + '\n  '.join(wires) + '''
  wire fault = |fault_code;
  wire starting = command==6 || command==8'h26;
  wire accept = tx_bits[63:56]===8'h00;
  wire atx_drain = !atx_busy && atx_count==0;
  '''
    # Observe registered SPI response after the edge. Keep the original SPI pin checks.
    text = text.replace('dut.engine.', '').replace('dut.command','command')
    text = text.replace('dut.fault','fault').replace('dut.running','running')
    text = text.replace('integer cycles=', probes+'integer cycles=')
    text = text.replace('if(locked && dut.request) begin', '''prior_reply=replying;
    prior_pc=pc;
    #1;
    if(locked && !prior_reply && replying) begin''')
    # The only POP in the pinned forwarding image retires from PC 43 to 44.
    assert [i for i,w in enumerate(images[2]) if w==encode('XFER_POP')] == [43]
    text = text.replace('q_retire && q_read','phase==3 && prior_pc==43 && pc==44')
    return text.replace('cycles,q_data','cycles,rx_shift')


def main(archive, models, reference):
    if not __debug__:
        raise RuntimeError('run without -O')
    ref = json.loads((reference/'report.json').read_text())
    assert ref['passed'] and ref['evidence']['trace.txt']==TRACE
    for name,h in ref['evidence'].items():
        assert sha((reference/name).read_bytes())==h, name
    for name in ref['sources']:
        path = (root/'src' if name.endswith('.v') else here)/name
        assert sha(path.read_bytes().replace(b'\r\n',b'\n')) == sha(
            subprocess.check_output(['git','show',f"f5865e9:{path.relative_to(root).as_posix()}"]))
    for name,h in json.loads((root/'scripts/store_inputs.json').read_text()).items():
        assert sha((root/name).read_bytes().replace(b'\r\n',b'\n'))==h
    assert sha(archive.read_bytes()) == ZIP
    with zipfile.ZipFile(archive) as z:
        design = z.read('tt_submission/'+TOP)
    assert sha(design)==NET
    cells = []
    for key,h in CELLS.items():
        path = models.resolve()/f'sg13cmos5l_{key}.v'
        assert sha(path.read_bytes())==h
        cells.append(str(path))
    (root/'runs').mkdir(exist_ok=True)
    out = Path(tempfile.mkdtemp(dir=root/'runs',prefix='swap-gl-'))
    print(out,flush=True)
    (out/TOP).write_bytes(design)
    (out/'mapped.sv').write_text(mapped_bench())
    (out/'frames.vec').write_text('\n'.join(vectors())+'\n')
    (out/'images.hex').write_text(''.join(f'{w:06x}\n' for words in images for w in words))
    for name in ('frames.vec','images.hex'):
        assert (out/name).read_text()==(reference/name).read_text()
    report = dict(commit=subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip(),
                  rtl=ref['commit'],archive=ZIP,netlist=NET,pdk='CMOS5L functional',cells=CELLS,
                  images=ref['images'],invocation=sys.argv,driver=sha(Path(__file__).read_bytes()),
                  commands=[],passed=False)

    def run(name,*args):
        start=time.monotonic()
        with (out/(name+'.log')).open('wb') as stream:
            p=subprocess.run(args,cwd=out,stdout=stream,stderr=subprocess.STDOUT,timeout=600)
        report['commands'].append([name,p.returncode,round(time.monotonic()-start,2),*args])
        log=(out/(name+'.log')).read_text(errors='replace')
        if p.returncode or '** Fatal:' in log or '** Error:' in log:
            raise RuntimeError(log[-750:])
        return log

    try:
        report['version']=run('version','vsim','-version')
        run('library','vlib','work')
        run('compile','vlog','-sv','+define+FUNCTIONAL','+define+SIM',*cells,TOP,'mapped.sv')
        log=run('sim','vsim','-c','-do','onerror {quit -code 1}; run -all; quit -f',
                '-onfinish','exit','swap_tb')
        assert 'PASS swap 3980576 cycles 267 commands' in log and 'Errors: 0,' in log
        assert (out/'trace.txt').read_text()==(reference/'trace.txt').read_text()
        report['result']=audit(out)
        assert report['result']==ref['result']
        report['passed']=True
        print('PASS matched RTL trace, models and negative controls')
    finally:
        report['files']={p.name:sha(p.read_bytes()) for p in out.iterdir()
                         if p.suffix in ('.sv','.log','.hex','.vec','.txt')}
        (out/'report.json').write_text(json.dumps(report,indent=2))


if __name__=='__main__':
    main(*map(Path,sys.argv[1:]))
