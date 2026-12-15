"""Four-byte requests and two-byte checked replies on separate UART pins."""
import argparse
import json
from pathlib import Path

from experiments.serial_rx.packet_assessment import (
    ROOT, PacketEngine, armed, compile_trial, packet, program, uart_episode)
from experiments.serial_rx.packet_variants import ReuseEngine, reuse_program, XOR_RX_IMM, BR_TX_RX


class ReuseRecoveryEngine(ReuseEngine, PacketEngine):
    pass


def exchange_program(reuse=False, current=False, recover=False):
    # Single ECHO command, command=1. Reply is payload, 1 XOR payload.
    if reuse:
        _,_,source=reuse_program(commands=(1,),recover=recover)
    else:
        _,_,source=program(not current,commands=(1,),recover=recover)
    lines=source.splitlines()
    index=lines.index('recover:') if recover else len(lines)
    assert lines[index-1]=='JMP seek'
    second=[]
    if reuse:
        second+=['XOR_RX_IMM 1']  # Undo the validation transform: payload -> received check.
    second+=['MOV_RX_TX','second:', 'LOOP 8','OUT 2,0','DELAY 173','bit2:',
             'TXBIT P1,LSB','DELAY 172','DJNZ bit2','OUT 2,2','DELAY 171','JMP seek']
    lines[index-1:index]=second
    # Translate the zero-register private syntax alongside the accumulator trial syntax.
    patches={}
    translated=[]
    count=0
    for line in lines:
        if line.startswith(('XOR_RX_IMM','BR_TX_RX')):
            patches[count]=line
            translated.append('CLEAR_RX')
        else:
            translated.append(line)
        if not line.endswith(':'):
            count+=1
    words,meta,_=compile_trial(translated)
    for index,line in patches.items():
        op,arg=line.split()
        words[index]=(XOR_RX_IMM | int(arg)<<8 if op=='XOR_RX_IMM'
                      else BR_TX_RX | meta['labels'][arg]<<8)
    return words,meta,'\n'.join(lines)+'\n'


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out',type=Path,default=ROOT/'runs/packet-exchange')
    args=parser.parse_args()
    out=args.out.resolve()
    out.mkdir(parents=True,exist_ok=True)
    record=dict(result='FAIL',model_only=True,candidates={})
    try:
        for reuse,current,recover,name in [(False,True,False,'current'),
                                          (False,False,False,'accumulator'),
                                          (True,False,False,'reuse'),
                                          (True,False,True,'reuse_recoverable')]:
            words,meta,source=exchange_program(reuse,current,recover)
            (out/(name+'_exchange.pseudo.asm')).write_text(source)
            (out/(name+'_exchange.hex')).write_text(''.join(f'{w:06x}\n' for w in words))
            values=(0,255) if current else range(256)
            groups=[(packet(0xA5,1,v),0,-1) for v in values]
            expected=[b for v in values for b in (v,1^v)]
            engine_type=ReuseRecoveryEngine if recover else ReuseEngine
            e=armed(not reuse and not current,words,meta['labels'],engine=engine_type() if reuse else None)
            result=uart_episode(e,groups,expected)
            assert not result['overrun']
            record['candidates'][name]=dict(program=meta,measurements=result,
                requests=len(values),reply_frames=2*len(values),reply_packet_check='reply[0] XOR reply[1] == command')
            if recover:
                checks={}
                for n in (1,2,3):
                    e=armed(False,words,meta['labels'],engine=engine_type())
                    checks[f'truncated_{n}']=uart_episode(e,
                        [(packet(0xA5,1,0)[:n],5000,-1),(packet(0xA5,1,255),2500,-1)],[255,254])
                for bad in range(4):
                    e=armed(False,words,meta['labels'],engine=engine_type())
                    checks[f'bad_stop_{bad}']=uart_episode(e,
                        [(packet(0xA5,1,0),5000,bad),(packet(0xA5,1,255),2500,-1)],[255,254])
                record['candidates'][name]['recovery_checks']=checks
            print(name,'PASS',meta['words'],flush=True)
        record['result']='PASS'
    finally:
        (out/'exchange.json').write_text(json.dumps(record,indent=2)+'\n')


if __name__=='__main__':
    main()
