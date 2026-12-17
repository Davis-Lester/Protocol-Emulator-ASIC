"""Verify actual 24-bit images on the cycle model and independent UART pins."""
import binascii, hashlib, json, platform, random, subprocess, sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT))
from experiments.variable_packet.byte_isa import *
from experiments.serial_rx.packet_assessment import uart_episode
from experiments.variable_packet.study import frame
from tools.isa_v2 import SerialWord, branch_rx
from model.engine import Fault

def load(words,enabled=True):
    e=ByteEngine(enabled=enabled);e.load_program(words);e.configure_receiver(engine_owner=True);e.start();return e

def operations():
    checks=0
    for name in NAMES:
        for arg in range(256):
            word=TAG|NAMES.index(name)<<16|arg<<8
            try:decoded=decode(word)
            except ValueError:
                assert arg>LIMITS[name]
                e=load([word,0]);e.tick(4);assert e.fault==Fault.ILLEGAL_INSTRUCTION
            else:
                assert decoded==(name,arg) and encode(*decoded)==word
                for model in [ByteEngine(enabled=False),ReuseRecoveryEngine()]:
                    model.load_program([word,0]);model.start();model.tick(4)
                    assert model.fault==Fault.ILLEGAL_INSTRUCTION
            checks+=1
    # Packed transfer space and legacy branches cannot alias this escape.
    for clock in range(8):
        for tx in range(8):
            if tx==clock:continue
            for bits in range(1,9):
                w=SerialWord(clock,bits,tx=tx).encode();assert w&0xF000FF!=TAG
    for value in range(256):
        for target in range(64):assert branch_rx(target,value)&0xF000FF!=TAG
    # CRC uses eight actual, nonretiring bit updates and preserves registers.
    for seed in (0,0xffff):
        for value in range(256):
            e=load([encode('CRC_FEED',0),encode('CRC_STEP'),0]);e.crc=seed;e.rx_shift=value;e.tx_shift=0xa6;e.loop_count=37;e.rx_parity=1
            e.tick(4)
            for i in range(8):
                row=e.tick(4);assert row.retired==(i==7) and e.pc==(2 if i==7 else 1)
            assert e.crc==binascii.crc_hqx(bytes([value]),seed)
            assert (e.rx_shift,e.tx_shift,e.loop_count,e.rx_parity)==(value,0xa6,37,1)
    for value in range(256):
        for word in (encode('CRC_FEED',2),encode('CRC_FEED_IMM',value)):
            e=load([word,0]);e.crc=0xffff;e.tx_shift=value;e.rx_shift=0x53;e.tick(4)
            assert e.crc==0xffff^(value<<8) and e.rx_shift==0x53 and e.tx_shift==value
    for arg,expected in ((0,0),(1,0xffff)):
        e=load([encode('CRC_INIT',arg),0]);e.tick(4);assert e.crc==expected
    for name,setup in [('BR_RX_GT_CAP',lambda e:setattr(e,'rx_shift',16)),('BR_COUNT_ZERO',lambda e:setattr(e,'remaining',1)),('BR_BUF_END',lambda e:setattr(e,'valid_count',1))]:
        e=load([encode(name,63),0]);setup(e);e.tick(4);assert e.pc==1 and not e.fault
    for name in ('BR_RX_GT_CAP','BR_COUNT_ZERO','BR_BUF_END'):
        e=load([encode(name,63),0]);e.rx_shift=17;e.tick(4);assert e.fault==Fault.PC_RANGE
    e=load([0,encode('CALL',0)]);e.pc=1;e.tick(4);assert e.fault==Fault.PC_RANGE
    e=load([encode('RET'),0]);e.return_pc=63;e.tick(4);assert e.fault==Fault.PC_RANGE
    # Full buffer, readback, counter and first invalid access.
    e=load([encode('COUNT_RX'),encode('BUF_APPEND_RX'),encode('COUNT_DEC'),encode('BUF_REWIND'),encode('BUF_READ_RX'),0]);e.rx_shift=16;e.tick(4)
    for i in range(16):
        e.pc=1;e.rx_shift=i;e.tick(4);e.tick(4)
    assert e.valid_count==16 and e.remaining==0 and e.storage==list(range(16))
    e.pc=3;e.tick(4)
    for i in range(16):e.pc=4;e.tick(4);assert e.rx_shift==i
    e.pc=4;e.tick(4);assert e.trap_code==0x90 and not e.uio_oe
    for word,trap in [(encode('COUNT_DEC'),0x91),(encode('RET'),0x93),(encode('COUNT_RX'),0x94)]:
        e=load([word,0]);e.rx_shift=17;e.tick(4);assert e.trap_code==trap
    e=load([encode('CALL',1),encode('CALL',2),0]);e.tick(4);e.tick(4);assert e.trap_code==0x92
    e=load([encode('CALL',63),0]);e.tick(4);assert e.fault==Fault.PC_RANGE and e.return_pc is None
    e=load([encode('CALL',2),0,encode('RET')]);e.tick(4);assert e.pc==2 and e.return_pc==1;e.tick(4);assert e.pc==1 and e.return_pc is None
    for action in ('stop','clear','reset','deselect'):
        e=load([encode('CRC_STEP'),0]);e.tick(4);assert e.crc_left==7
        e.saved_length=e.remaining=e.valid_count=e.cursor=1;e.return_pc=1
        if action=='stop':e.tick(4,stop=True)
        elif action=='deselect':e.tick(4,ena=False)
        elif action=='reset':e.tick(4,reset=True)
        else:e.stop();e.clear()
        assert (e.saved_length,e.remaining,e.valid_count,e.cursor,e.crc,e.crc_left,e.return_pc)==(0,0,0,0,0,0,None)
    # Untaken targets are checked at execution only if taken.
    e=load([encode('BR_COUNT_ZERO',63),0]);e.remaining=1;e.tick(4);assert not e.fault and e.pc==1
    e=load([encode('BR_COUNT_ZERO',63),0]);e.tick(4);assert e.fault==Fault.PC_RANGE
    # Deliberate corruption is rejected by the independent CRC oracle.
    e=load([encode('CRC_FEED_IMM',1),encode('CRC_STEP'),0]);e.crc=0xffff
    for _ in range(9):e.tick(4)
    assert e.crc!=binascii.crc_hqx(b'\x02',0xffff)
    return dict(operand_encodings_checked=checks,crc_byte_seed_cases=512,feed_source_cases=512,boundaries='PASS',lifecycle='PASS',disabled_and_legacy='PASS')

def main():
    out=ROOT/'runs/variable-packet-encoded';out.mkdir(parents=True,exist_ok=True)
    record=dict(result='FAIL',model_only=True,python=sys.version,platform=platform.platform(),source_commit=subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip(),git_status=subprocess.check_output(['git','status','--short'],cwd=ROOT,text=True),cases={})
    try:
        record['operations']=operations()
        source=(ROOT/'experiments/variable_packet/crc16_reply.asm').read_text()
        words,labels=compile_source(source);assert len(words)==59
        assert compile_source(disassemble_private(words))[0]==words
        (out/'crc16_reply.hex').write_text(''.join(f'{w:06x}\n' for w in words))
        (out/'crc16_reply.disasm').write_text(disassemble_private(words))
        (out/'crc16_reply.listing').write_text(''.join(f'{i:02d} {w:06x} {line}\n' for i,(w,line) in enumerate(zip(words,disassemble_private(words).splitlines()))))
        record['program']=dict(words=len(words),bytes=3*len(words),free_words=64-len(words),labels=labels,image_sha256=hashlib.sha256(bytes.fromhex(''.join(f'{w:06x}' for w in words))).hexdigest())
        def episode(name,groups,expected):
            e=load(words);e.checksum_pcs={labels['checksum_hi'],labels['checksum_lo']};e.send_pc=labels['send']
            m=uart_episode(e,groups,expected,tail=45000)
            assert not e.fault and e.running and e.return_pc is None
            record['cases'][name]=m
        for n in range(17):
            payload=[(i*73+n)&255 for i in range(n)];req=frame(payload,'crc16')
            episode('length_'+str(n),[(req,0,-1)],[0x5a,*req[1:]])
            print('PASS encoded length',n,flush=True)
        good=frame([0,0xa5,255],'crc16');reply=[0x5a,*good[1:]]
        for i in range(1,len(good)):
            episode('truncated_'+str(i),[(good[:i],8000,-1),(good,0,-1)],reply)
        for i in range(len(good)):
            episode('bad_stop_'+str(i),[(good,8000,i),(good,0,-1)],reply)
        for value in (17,255):episode('bad_length_'+str(value),[(frame([],'crc16',length=value),8000,-1),(good,0,-1)],reply)
        for i in (-1,-2):
            bad=good.copy();bad[i]^=1;episode('bad_crc_'+str(i),[(bad,8000,-1),(good,0,-1)],reply)
        episode('bad_command',[(frame([],'crc16',command=2),8000,-1),(good,0,-1)],reply)
        # Same committed program, repeated packets and boundary payloads.
        groups=[];expected=[]
        for payload in ([0]*16,[255]*16,[0xa5]*16,[]):
            req=frame(payload,'crc16');groups.append((req,45000,-1));expected.extend([0x5a,*req[1:]])
        episode('repeated_boundary_payloads',groups,expected)
        bad_words=words.copy();bad_words[labels['send']]=0xC0005B
        e=load(bad_words);e.checksum_pcs={labels['checksum_hi'],labels['checksum_lo']};e.send_pc=labels['send']
        req=frame([],'crc16')
        try:uart_episode(e,[(req,0,-1)],[0x5a,*req[1:]],tail=45000)
        except AssertionError as failure:
            detail=failure.args[0]
            assert isinstance(detail,tuple) and detail[0][0]==0x5b and detail[1][0]==0x5a and not e.fault
            record['negative_control']='Independent UART oracle rejected corrupted reply delimiter'
        else:raise AssertionError('UART checker missed corrupted image')
        record['result']='PASS'
    finally:
        paths=[*sorted((ROOT/'experiments/variable_packet').glob('*')),*sorted((ROOT/'tools').glob('*.py')),ROOT/'model/engine.py',ROOT/'experiments/serial_rx/packet_contract_checks.py',ROOT/'experiments/serial_rx/packet_assessment.py',ROOT/'experiments/serial_rx/packet_variants.py',ROOT/'experiments/serial_rx/autonomous.py',ROOT/'experiments/serial_rx/study.py',ROOT/'experiments/programmable_serial/engine.py']
        record['source_sha256']={str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in paths if p.is_file()}
        (out/'results.json').write_text(json.dumps(record,indent=2)+'\n')
    print('PASS encoded CRC16 program',record['program'],'cases',len(record['cases']),flush=True)
if __name__=='__main__':main()
