"""Reproduce measurements and exact program images; software model only."""
from pathlib import Path
import hashlib,json,platform,subprocess,sys
from experiments.full_duplex_isa.model import *
from experiments.full_duplex_isa.verify import SPI_BRIDGE,UART_RELAY,COUNTED,spi_episode,crc_spi_episode
ROOT=Path(__file__).resolve().parents[2]

def main():
    if not __debug__:raise SystemExit('Assertions required')
    out=ROOT/'runs/full-duplex-isa';out.mkdir(parents=True,exist_ok=True)
    valid=[];reserved=0
    for op in range(16):
        for arg in range(256):
            w=TAG|(op<<16)|(arg<<8)
            try:decode(w);valid.append(w)
            except ValueError:reserved+=1
    branches=[encode('BR_EVENT',mask,target) for mask in range(1,64) for target in range(64)]
    # Every assigned private word must fault in the unchanged current model.
    for w in valid+branches:
        e=TxEngine();e.load_program([w]);e.start();e.tick();assert e.fault
    programs={}
    for name,source in [('spi_uart_bridge',SPI_BRIDGE),('uart_event_relay',UART_RELAY),('counted_spi',COUNTED)]:
        words=compile_source(source);assert len(words)<=64 and compile_source(listing(words))==words
        (out/(name+'.hex')).write_text(''.join(f'{w:06x}\n' for w in words),encoding='ascii')
        programs[name]=dict(words=len(words),bytes=3*len(words),free_words=64-len(words),image_sha256=hashlib.sha256(b''.join(w.to_bytes(3,'big') for w in words)).hexdigest(),image_hex=[f'{w:06x}' for w in words],source=source)
    crc=crc_spi_episode();assert crc['words']==53
    combined=compile_source('\n'.join('XFER_IMM '+str(i) for i in range(8))+'\n'+(ROOT/'experiments/autonomous_tx/crc16_reply.asm').read_text())
    programs['crc16_and_spi']=dict(words=len(combined),bytes=len(combined)*3,free_words=64-len(combined),image_sha256=hashlib.sha256(b''.join(w.to_bytes(3,'big') for w in combined)).hexdigest())
    record=dict(result='PASS encoded software model only',command='python -B -m experiments.full_duplex_isa.run',exit_code=0,source_commit=subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip(),python=sys.version,platform=platform.platform(),programs=programs,crc_spi=crc,assigned_primary_words=len(valid),rejected_reserved_primary_words=reserved,assigned_branch_words=len(branches),production_rejects_all_assigned=True,spi_cases=[spi_episode(mode,msb,h) for mode in range(4) for msb in [False,True] for h in [3,10]],profile_record_hex=Profile().pack().hex(),limits=['Private model only: production encoders/RTL/capability unchanged','No RTL/GDS/FPGA/KV260 run','Clocked byte-per-CS protocol only; no continuous-CS block transfer or DMA','Independent peers verify model pin behavior; no RTL equivalence or silicon timing claim'])
    paths=[*sorted((ROOT/'experiments/full_duplex_isa').glob('*.py')),ROOT/'verification/test_full_duplex_isa.py',ROOT/'experiments/autonomous_tx/model.py',ROOT/'experiments/autonomous_tx/crc16_reply.asm',ROOT/'experiments/variable_packet/byte_isa.py',ROOT/'experiments/programmable_serial/engine.py',ROOT/'model/engine.py']
    record['source_sha256']={str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}
    (out/'results.json').write_text(json.dumps(record,indent=2)+'\n',encoding='utf-8');print(record['result'],{n:p['words'] for n,p in programs.items()},'assigned',len(valid)+len(branches))
if __name__=='__main__':main()
