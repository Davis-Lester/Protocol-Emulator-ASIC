"""One continuous RTL instance. Only the initial power-up uses reset."""
from pathlib import Path
from binascii import crc_hqx
import hashlib, json, subprocess, tempfile
from experiments.full_crc.study import root, wire, code, play, capture, validate, sent_period
from experiments.store_rtl.vectors import Frames
from experiments.minimal_delay.verify import compare, image, reverse
from experiments.full_duplex_isa.model import QueuedEngine, Profile
from experiments.autonomous_tx.model import Config
from tools.assembler import assemble

here = Path(__file__).resolve().parent
nec = [0x34, 0xcb, 0x96, 0x69]
samples = {1: [0x123456, 0xabcdef], 4: [0, 0xffffff, 0x801122]}
forward = assemble((root/'programs/crc16_forward_spi.asm').read_text(), isa=2)
images = [code, image('nec'), forward, code]
tx = Config(bit_ticks=435)
spi = Profile(half_period=1280)
body = bytes([1, 1, 0xfb])
valid = b'\xa5' + body + crc_hqx(body, 65535).to_bytes(2, 'big')
bad = valid[:-1] + bytes([valid[-1]^1])
stats, nec_edges = compare('nec', nec)

def vectors():
    f = Frames(True)
    c = f.command
    for phase, words in enumerate(images, 1):
        f.install(words)
        f.state()
        if phase in samples:
            values = samples[phase]
            data = wire(values)
            f.host.load(data)
            f.state(2,len(data))
            f.host.play(len(data), cyclic=True)
            f.add(1, 2550 + sum(map(sent_period, values)) + 13*len(data))
        elif phase == 2:
            c(10, bytes(map(reverse, nec)))
            c(6)
            f.add(1, stats['cycles']+64)
        else:
            c(18, (7500).to_bytes(2,'big'))
            c(17,b'\x01')
            c(14,bytes.fromhex('01b3f5'))
            for op, data in [(19,tx.pack()),(24,spi.pack())]:
                for j in range(3):
                    c(op+j,data[4*j:4*j+4])
            c(6)
            f.add(2,10000,data=int.from_bytes(bad,'big'))
            f.add(2,60000,data=int.from_bytes(valid,'big'))
            f.add(3)
        c(1)
        f.add(4)
        if phase == 3:
            c(0x16)
            c(0x1b)
    return f.rows

def sha(data):
    return hashlib.sha256(data).hexdigest()

def main():
    assert __debug__
    (root/'runs').mkdir(exist_ok=True)
    out=Path(tempfile.mkdtemp(dir=root/'runs',prefix='protocol-swap-'))
    print(out,flush=True)
    paths=[root/'src'/(x+'.v') for x in 'protocol_emulator protocol_core protocol_spi queued_transfer timed_rx autonomous_tx'.split()]
    paths.append(here/'swap_tb.sv')
    manifest=json.loads((root/'scripts/store_inputs.json').read_text())
    for name,h in manifest.items():
        assert sha((root/name).read_bytes().replace(b'\r\n',b'\n'))==h
    rows=vectors()
    (out/'frames.vec').write_text('\n'.join(rows)+'\n')
    report=dict(commit=subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip(),
                sources={p.name:sha(p.read_bytes()) for p in paths + list(here.glob('*.py'))},
                pdk='none, RTL',commands=[],passed=False,images=[])
    for i,words in enumerate(images,1):
        (out/f'{i}.hex').write_text(''.join(f'{w:06x}\n' for w in words))
        report['images'].append([len(words),sha(b''.join(w.to_bytes(3,'big') for w in words))])
    identities = report['images']
    assert identities[0] == identities[3] == [64, '277e2cde583fbfd672d7591174e99f946bd5dfc437ac0d5fc8d2d24a62569922']
    assert identities[1] == [29,stats['sha256']]
    assert identities[2] == [47,json.loads((root/'test/reprogram/images.json').read_text())['forward']['encoded_sha256']]
    (out/'images.hex').write_text(''.join((out/f'{i}.hex').read_text() for i in range(1,5)))
    def run(name,*args):
        p=subprocess.run(args,cwd=out,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=300)
        (out/(name+'.log')).write_bytes(p.stdout)
        report['commands'].append([name,p.returncode,*args])
        log=p.stdout.decode(errors='replace')
        if p.returncode or '** Fatal:' in log or '** Error:' in log:
            raise RuntimeError(log[-700:])
        return log
    try:
        report['version']=run('version','vsim','-version')
        run('library','vlib','work')
        run('compile','vlog','-sv',*map(str,paths))
        log=run('sim','vsim','-c','-do','onerror {quit -code 1}; run -all; quit -f','-onfinish','exit','swap_tb')
        assert 'PASS swap 3980576 cycles 267 commands' in log and 'Errors: 0, Warnings: 0' in log
        from .score import audit
        report['result']=audit(out)
        report['evidence']={p.name:sha(p.read_bytes()) for p in out.iterdir()
                            if p.suffix in ('.hex','.vec','.txt','.log')}
        report['passed']=True
        print(report['result'])
    finally:
        (out/'report.json').write_text(json.dumps(report,indent=2))

if __name__=='__main__':
    main()
