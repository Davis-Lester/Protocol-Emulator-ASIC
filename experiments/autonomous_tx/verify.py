"""Encoded program verification with independent UART and CRC oracles."""
import binascii,hashlib,json,platform,subprocess,sys
from pathlib import Path
from experiments.autonomous_tx.model import *
from experiments.duplex.study import Decoder,trial,WORDS as OLD_WORDS
from experiments.variable_packet.study import frame
ROOT=Path(__file__).resolve().parents[2]
SOURCE=ROOT/'experiments/autonomous_tx/crc16_reply.asm'
WORDS=compile_source(SOURCE.read_text())

def episode(lengths,*,depth=32,groups=None,words=None):
    e=TxEngine(depth=depth);e.load_program(WORDS if words is None else words);e.configure_receiver(engine_owner=True);e.configure_tx(Config());e.start()
    wire=bytearray([1]*20);expected=[];ends=[]
    if groups is None:
        groups=[]
        for k,n in enumerate(lengths):
            req=frame([(k*29+j*73)&255 for j in range(n)],'crc16');groups.append((req,0,-1,True))
    for req,gap,bad_stop,valid in groups:
        for j,b in enumerate(req):
            for level in [0,*((b>>i)&1 for i in range(8)),int(j!=bad_stop)]:wire.extend([level]*174)
        if valid:expected.extend([0x5a,*req[1:]]);ends.append(len(wire))
        wire.extend([1]*gap)
    wire.extend([1]*45000);decoder=Decoder();peak=0;stalls=0
    for t,pin in enumerate(wire,1):
        row=e.tick(pin<<2);assert not e.fault
        decoder.step(t,(row.uio_out>>1)&1 if row.uio_oe&2 else 1);peak=max(peak,len(e.receiver.fifo))
        stalls+=int(not row.retired and row.word is not None and row.word&0xF000FF==TAG)
    assert decoder.bytes==expected,('UART mismatch',decoder.bytes[:30],expected[:30])
    offset=0
    while offset<len(decoder.bytes):
        size=decoder.bytes[offset+2]+5;p=decoder.bytes[offset:offset+size]
        assert binascii.crc_hqx(bytes(p[1:-2]),0xffff)==int.from_bytes(bytes(p[-2:]),'big');offset+=size
    assert not e.tx_queue and e.active_tx is None
    return {'requests_replied':len(ends),'reply_bytes':len(decoder.bytes),'rx_peak':peak,'tx_peak':e.tx_peak,'enqueue_stall_cycles':stalls,'cycles':len(wire),'first_reply_starts':decoder.starts[:1],'host_operations_during_run':0}

def main():
    if not __debug__:raise SystemExit('Run with Python assertions enabled')
    out=ROOT/'runs/autonomous-tx';out.mkdir(parents=True,exist_ok=True)
    record={'result':'FAIL','model_only':True,'source_commit':subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip(),'python':sys.version,'platform':platform.platform(),'cases':{}}
    try:
        assert len(WORDS)==45 and compile_source(listing(WORDS))==WORDS
        (out/'crc16.hex').write_text(''.join(f'{w:06x}\n' for w in WORDS));(out/'crc16.disasm').write_text(listing(WORDS))
        record['program']={'words':len(WORDS),'bytes':len(WORDS)*3,'free_words':64-len(WORDS),'image_sha256':hashlib.sha256(b''.join(w.to_bytes(3,'big') for w in WORDS)).hexdigest()}
        for n in range(17):
            record['cases'][f'length_{n}']=episode([n]);print('PASS encoded length',n,flush=True)
        record['cases']['stream_32_maximum']=episode([16]*32)
        record['cases']['mixed']=episode([0,16,8,0,16,8])
        good=frame([0x12,0xa5,0xff],'crc16')
        for k in [-1,-2]:
            bad=good.copy();bad[k]^=1;record['cases'][f'bad_crc_{k}']=episode([],groups=[(bad,8000,-1,False),(good,0,-1,True)])
        for k in range(len(good)):
            record['cases'][f'bad_stop_{k}']=episode([],groups=[(good,8000,k,False),(good,0,-1,True)])
        for k in range(1,len(good)):
            record['cases'][f'truncated_{k}']=episode([],groups=[(good[:k],8000,-1,False),(good,0,-1,True)])
        for command,length in [(2,0),(1,17),(1,255)]:
            bad=frame([],'crc16',command=command,length=length)
            record['cases'][f'reject_{command}_{length}']=episode([],groups=[(bad,8000,-1,False),(good,0,-1,True)])
        bad=WORDS.copy();bad[next(i for i,w in enumerate(bad) if w==encode('TX_IMM',90))]=encode('TX_IMM',91)
        try:episode([0],words=bad)
        except AssertionError as error:
            assert error.args and error.args[0][0]=='UART mismatch';record['negative_control']='PASS independent UART oracle rejects wrong delimiter'
        else:raise AssertionError('Negative control missed')
        record['configuration_record_hex']=Config().pack().hex();record['capability_bit_proposal']=CAPABILITY;record['result']='PASS'
    finally:
        paths=[*sorted((ROOT/'experiments/autonomous_tx').glob('*')),ROOT/'experiments/variable_packet/byte_isa.py',ROOT/'experiments/duplex/study.py',ROOT/'model/engine.py',ROOT/'tools/assembler.py',ROOT/'verification/test_autonomous_tx_model.py']
        record['source_sha256']={str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in paths if p.is_file()}
        (out/'results.json').write_text(json.dumps(record,indent=2)+'\n')
    print('PASS encoded TX program',record['program'],'cases',len(record['cases']),flush=True)
if __name__=='__main__':main()
