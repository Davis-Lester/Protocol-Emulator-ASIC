"""Boundary checks for proposed operations and combined zero-register recovery."""
import argparse
import json
from pathlib import Path

from experiments.serial_rx.packet_assessment import (
    ROOT, PacketEngine, RX_OR, RX_DISCARD, armed, packet, uart_episode)
from experiments.serial_rx.packet_variants import (
    ReuseEngine, XOR_RX_IMM, BR_TX_RX, reuse_program)
from experiments.serial_rx.autonomous import AutonomousEngine
from model.engine import Fault


class ReuseRecoveryEngine(ReuseEngine, PacketEngine):
    """Compose candidate decoders; the accumulator instructions are unused."""


def boundaries():
    for word in (XOR_RX_IMM | 255<<8,BR_TX_RX, RX_OR, RX_DISCARD):
        e=AutonomousEngine()
        e.load_program([word,0])
        e.start()
        e.tick(4)
        assert e.fault==Fault.ILLEGAL_INSTRUCTION
    for engine in (PacketEngine,ReuseEngine):
        op=BR_TX_RX if engine is ReuseEngine else 0xE0002A
        e=engine()
        e.load_program([op | 63<<8,0])
        e.start()
        e.rx_shift=1
        e.tick(4)
        assert e.pc==1 and not e.fault
        e.stop()
        e.start()
        e.tick(4)
        assert e.fault==Fault.PC_RANGE and e.uio_oe==0
    def new():
        e=PacketEngine()
        e.load_program([RX_OR | 2<<8,0,RX_DISCARD,0])
        e.configure_receiver(engine_owner=True)
        e.start()
        return e
    # Completing frame only becomes consumable on the next edge.
    e=new()
    e.receiver.state='stop'
    e.receiver.due=1
    e.receiver.word=0x69
    e._sync2=4
    e.tick(4)
    assert e.pc==0 and list(e.receiver.fifo)==[0x69]
    e.tick(4)
    assert e.pc==1 and e.rx_shift==0x69 and not e.receiver.fifo
    # Full FIFO replacement cannot be reported as an overrun.
    e=new()
    e.receiver.fifo.extend([0x12,0x34])
    e.receiver.state='stop'
    e.receiver.due=1
    e.receiver.word=0x56
    e._sync2=4
    e.tick(4)
    assert e.rx_shift==0x12 and list(e.receiver.fifo)==[0x34,0x56]
    assert not e.receiver.overrun
    # Sticky error wins over queued data, branch preserves queue, explicit discard clears.
    for flag in ('framing_error','overrun'):
        e=new()
        e.receiver.fifo.append(0xA5)
        setattr(e.receiver,flag,True)
        e.tick(4)
        assert e.pc==2 and list(e.receiver.fifo)==[0xA5] and not e.fault
        e.tick(4)
        assert not e.receiver.fifo and not e.receiver.framing_error and not e.receiver.overrun
        assert e.receiver_enabled and e.engine_owns_rx
    e=new()
    e.receiver_enabled=False
    e.tick(4)
    assert e.fault==Fault.ILLEGAL_INSTRUCTION
    e=new()
    e.engine_owns_rx=False
    e.tick(4)
    assert e.fault==Fault.ILLEGAL_INSTRUCTION
    for enabled,owner in ((False,True),(True,False)):
        e=PacketEngine()
        e.load_program([RX_DISCARD,0])
        e.configure_receiver(engine_owner=owner)
        e.receiver_enabled=enabled
        e.start()
        e.tick(4)
        assert e.fault==Fault.ILLEGAL_INSTRUCTION
    e=new()
    e.receiver.fifo.append(0x55)
    e.tick(4,stop=True)
    assert not e.running and not e.receiver_enabled and not e.receiver.fifo and e.rx_shift==0
    e=new()
    e.receiver.fifo.append(0x55)
    e.tick(4,reset=True)
    assert not e.running and not e.receiver_enabled and not e.receiver.fifo
    return ['current ISA rejects all four new operations','taken and untaken out-of-range branches',
            'pre-edge FIFO visibility','full pop and push on same edge','sticky error priority',
            'explicit queue discard','owner and enable validation','STOP and reset priority']


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out',type=Path,default=ROOT/'runs/packet-contract')
    out=parser.parse_args().out.resolve()
    out.mkdir(parents=True,exist_ok=True)
    result=dict(result='FAIL',boundaries=[],combined_recovery={},model_only=True)
    try:
        result['boundaries']=boundaries()
        words,meta,source=reuse_program(recover=True)
        (out/'reuse_recoverable.pseudo.asm').write_text(source)
        (out/'reuse_recoverable.hex').write_text(''.join(f'{w:06x}\n' for w in words))
        result['program']=meta
        def run(name,groups,expected):
            e=armed(False,words,meta['labels'],engine=ReuseRecoveryEngine())
            result['combined_recovery'][name]=uart_episode(e,groups,expected)
        for n in (1,2,3):
            run(f'truncated_{n}',[(packet(0xA5,1,0)[:n],5000,-1),
                                 (packet(0xA5,1,255),2500,-1)],[255])
        for bad in range(4):
            run(f'bad_stop_{bad}',[(packet(0xA5,1,0),5000,bad),
                                   (packet(0xA5,2,0),2500,-1)],[90])
        # A sync marker is not an escaped delimiter. Embedded valid substrings can be accepted.
        run('embedded_valid_subframe',[([0xA5,0x80,0xA5,1,2,3],2500,-1)],[2])
        # Idle receive must be unbounded, even if a frame crosses an idle timeout boundary.
        run('idle_boundary',[([],2500,-1),(packet(0xA5,1,0x96),2500,-1)],[0x96])
        # The smaller arithmetic path must reject corrupted checks and fields too.
        plain_words,plain_meta,_=reuse_program()
        damaged=[]
        for command in (1,2):
            for field in (1,2,3):
                for bit in range(8):
                    p=packet(0xA5,command,0x96)
                    p[field]^=1<<bit
                    damaged.append((p,2500,-1))
        damaged += [(packet(0xA5,1,0),2500,-1),(packet(0xA5,2,0),2500,-1)]
        e=armed(False,plain_words,plain_meta['labels'],engine=ReuseEngine())
        result['zero_register_corruption']=uart_episode(e,damaged,[0,90])
        result['result']='PASS'
    finally:
        (out/'contract.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(result,indent=2))


if __name__=='__main__':
    main()
