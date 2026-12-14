"""Compare a zero-register alternative and existing PS/2 parity behavior."""
import argparse
import json
from pathlib import Path

from experiments.serial_rx.packet_assessment import (
    ROOT, PacketEngine, armed, compile_trial, packet, program, spi_episode, uart_episode)
from experiments.serial_rx.autonomous import AutonomousEngine
from tools.assembler import assemble

XOR_RX_IMM, BR_TX_RX = 0xE0003A, 0xE0004A


class ReuseEngine(AutonomousEngine):
    """Reuse RX and TX; these trial operations allocate no architectural state."""
    def _execute(self, word, pins):
        if word & 0xFF00FF == XOR_RX_IMM:
            self.rx_shift ^= (word >> 8) & 255
        elif word & 0xFFC0FF == BR_TX_RX:
            if self.tx_shift == self.rx_shift:
                return self._branch((word >> 8) & 63)
        else:
            return super()._execute(word, pins)
        self.pc += 1
        return True


def reuse_program(transport='uart', commands=(1,2), recover=False):
    _, _, source = program(True, transport=transport, commands=commands, recover=recover)
    lines, patches, command, count = [], {}, 0, 0
    for line in source.splitlines():
        if line.startswith('handler'):
            command = commands[int(line[len('handler'):-1])]
        if line in ('LOAD_ACC_RX','XOR_ACC_RX'):
            continue
        if line == 'LOAD_TX 90':
            line = 'MOV_RX_TX'
        if line == 'BR_ACC_RX send':
            patches[count] = XOR_RX_IMM | command << 8
            lines.append('CLEAR_RX')
            count += 1
            patches[count] = 'send' if command == commands[0] else 'ident'
            line = 'CLEAR_RX'
        if line == 'send:' and len(commands) > 1:
            lines += ['ident:', 'LOAD_TX 90']
            count += 1
        lines.append(line)
        if not line.endswith(':'):
            count += 1
    words, meta, source = compile_trial(lines)
    for index, word in patches.items():
        words[index] = BR_TX_RX | meta['labels'][word] << 8 if isinstance(word,str) else word
    # Emit readable private syntax after the public-assembler translation.
    listing=[]
    index=0
    for line in lines:
        if line.endswith(':'):
            listing.append(line)
            continue
        if index in patches:
            value=patches[index]
            line = f'BR_TX_RX {value}' if isinstance(value,str) else f'XOR_RX_IMM {(value>>8)&255}'
        listing.append(line)
        index+=1
    return words,meta,'\n'.join(listing)+'\n'


def ps2_parity_program():
    # Existing, production v1 program. Make parity visible as separate output tokens.
    source=(ROOT/'programs/ps2_rx.asm').read_text()
    return assemble(source),source


def ps2_episode(value, good=True):
    """Independent PS/2 source: start, 8 data bits, odd parity, stop."""
    words,_=ps2_parity_program()
    e=AutonomousEngine()
    e.load_program(words)
    e.start()
    parity=1 ^ (value.bit_count() & 1)
    if not good:
        parity ^= 1
    bits=[0,*((value>>b)&1 for b in range(8)),parity,1]
    # 60 us/bit; 30 us each half-period at nominal 20 MHz.
    wire=[12]*20
    for bit in bits:
        wire += [4 | bit<<3]*600 + [bit<<3]*600
    wire += [12]*1000
    for pins in wire:
        e.tick(pins)
    assert list(e.rx_fifo)==([value] if good else [])
    assert int(e.fault)==(0 if good else 7)
    if not good:
        assert e.trap_code==0x82 and not e.uio_oe
    return len(wire)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out',type=Path,default=ROOT/'runs/packet-variants')
    args=parser.parse_args()
    out=args.out.resolve()
    out.mkdir(parents=True,exist_ok=True)
    record=dict(result='FAIL',zero_register={},ps2={},model_only=True)
    try:
        for transport in ('uart','spi'):
            words,meta,source=reuse_program(transport)
            (out/(transport+'_reuse.pseudo.asm')).write_text(source)
            (out/(transport+'_reuse.hex')).write_text(''.join(f'{w:06x}\n' for w in words))
            outcomes=[]
            if transport=='uart':
                e=armed(False,words,meta['labels'],engine=ReuseEngine())
                groups=[(packet(0xA5,c,v),0,-1) for c in (1,2) for v in range(256)]
                expected=list(range(256))+[90]*256
                outcomes=uart_episode(e,groups,expected)
            else:
                for c in (1,2):
                    for v in range(256):
                        e=armed(False,words,meta['labels'],uart=False,engine=ReuseEngine())
                        outcomes.append(spi_episode(e,[c,v,c^v],[v if c==1 else 90]))
                outcomes=dict(transactions=len(outcomes),cycles=sorted(set(x['cycles'] for x in outcomes)),
                    checksum_capture_to_first_reply_sck_cycles=sorted(set(
                        x['checksum_capture_to_first_reply_sck_cycles'] for x in outcomes)))
            record['zero_register'][transport]=dict(program=meta,measurements=outcomes)
            print(transport,'PASS',meta['words'],flush=True)
        # Exhaust byte-wide immediate XOR independently of packet generation.
        p=ReuseEngine()
        for left in range(256):
            for imm in range(256):
                p.load_program([XOR_RX_IMM | imm<<8,BR_TX_RX | 3<<8,0,0])
                p.start()
                p.rx_shift,p.tx_shift=left,left^imm
                p.tick(4)
                assert p.rx_shift==left^imm and p.tx_shift==left^imm
                p.tick(4)
                assert p.pc==3
                p.stop()
        record['zero_register']['exhaustive_pairs']=65536
        words,source=ps2_parity_program()
        cycles=0
        # Bit popcount parity needs no new byte accumulator, XOR instruction or comparator.
        for value in (0,1,0x55,0x96,0xA5,0xFE,0xFF):
            cycles+=ps2_episode(value)
            cycles+=ps2_episode(value,False)
        record['ps2']=dict(program_words=len(words),program_bytes=3*len(words),
                           good_frames=7,bad_parity_frames=7,cycles=cycles,added_state_bits=0,
                           benefit_from_byte_accumulator='none for this frame format')
        record['result']='PASS'
    finally:
        (out/'variants.json').write_text(json.dumps(record,indent=2)+'\n')
    print(json.dumps(record,indent=2))


if __name__=='__main__':
    main()
