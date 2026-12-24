"""Frozen RC1 tests. Times are zero-based system clocks after START."""
from pathlib import Path
from hashlib import sha256
import json
import sys
from experiments.full_duplex_isa.model import QueuedEngine
from tools.assembler import assemble, disassemble

ROOT = Path(__file__).resolve().parent
DATA = dict(ws2812=[0x81,0x55,0xfe], lin=[0x92,0x96,0x69,0x6d],
            nec=[0x34,0xcb,0x96,0x69], dali=[0x01,0x7f],
            ps2=[0x5a,1], onewire=[0xcc,0xb4], sent=[])


def sent_source(payload):
    # Augmented fast channel, seed 5, status excluded. Host builds literal durations.
    table = [0,13,7,10,14,3,9,4,1,12,6,11,15,2,8,5]
    crc = 5
    for v in payload:
        crc = table[crc]^v
    code = ['OUT 1,1','OE 1,1']
    for length in [56]+[12+v for v in [0,*payload,table[crc]]]:
        code += ['OUT 1,0','DELAY 749','OUT 1,1',f'DELAY {(length-5)*150-1}']
    return '\n'.join(code+['OUT 1,0','DELAY 749','OUT 1,1','HALT'])


def program(k,payload):
    source = sent_source(payload) if k=='sent' else (ROOT/(k+'.asm')).read_text()
    words = assemble(source,isa=2)
    assert len(words)<=64 and words==assemble(disassemble(words,isa=2),isa=2)
    return words


def run(k, tx=None, payload=(1,2,3,4,5,6), power=1, present=True, fast=False):
    words = program(k,payload)
    e = QueuedEngine()
    od = {'onewire':1,'ps2':12}.get(k,0)
    e.configure_od(od)
    e.load_program(words)
    tx = DATA[k] if tx is None else tx
    if tx:
        e.write_tx_burst(tx)
    e.tick(255)
    e.tick(255)
    e.start()
    prev = 255
    edges = []
    retires = t = 0
    reset = slot = None
    while t<4000000:
        pins = prev
        if k=='onewire':
            if reset is not None and present and 1500<=t-reset<7500:
                pins &= 254
            if slot is not None and not power and 350<=t-slot<2400:
                pins &= 254
        r = e.tick(pins)
        retires += r.retired
        assert not (r.uio_oe & od & r.uio_out)
        line = r.uio_out & r.uio_oe | (255 ^ r.uio_oe)
        if line!=prev:
            edges.append((t,line))
            if k=='onewire' and len(edges)==2:
                reset=t
            if k=='onewire' and len(edges)==35:
                slot=t
            prev=line
        t+=1
        if not r.running:
            break
        # Optional test acceleration only for inert delay interiors on TX runs.
        if fast and not od and r.word>>20==3 and not r.retired and e._remaining>4:
            skip=e._remaining-3
            t+=skip
            e.cycle+=skip
            e._remaining-=skip
    assert not e.running and not e.tx_fifo if present else e.trap_code==65
    if present:
        assert not e.fault, (k,t,e.fault)
    return dict(words=len(words),sha256=sha256(b''.join(w.to_bytes(3,'big') for w in words)).hexdigest(),
                cycles=t,retired=retires,preload=list(tx),rx=list(e.rx_fifo),trap=e.trap_code,edges=edges)


if __name__=='__main__':
    (ROOT.parents[1]/'runs').mkdir(exist_ok=True)
    for name in DATA:
        result=run(name,fast='--fast' in sys.argv)
        print(name,result['words'],result['cycles'],result['rx'],result['edges'][:7],result['edges'][-3:],flush=True)
        logpath = ROOT.parents[1]/'runs'/(name+'.json')
        logpath.write_text(json.dumps(result))
