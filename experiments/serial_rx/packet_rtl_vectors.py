"""Independent UART peer plus edge-by-edge vectors from the assessed model."""
from pathlib import Path

from experiments.serial_rx.packet_contract_checks import ReuseRecoveryEngine
from experiments.serial_rx.autonomous import AutonomousEngine, frame
from experiments.serial_rx.packet_exchange import exchange_program
from experiments.serial_rx.packet_assessment import RX_OR, RX_DISCARD
from model.engine import Engine
from tools.assembler import assemble, disassemble

ROOT=Path(__file__).resolve().parents[2]


class Vectors:
    def __init__(self,path):
        self.file=path.open('w',encoding='ascii')
        self.rows=0
        self.cases=[]
        self.e=ReuseRecoveryEngine()
        self.collect=False
        self.replies=[]
        self.due=None
        self.slot=0
        self.decoded=0
        self.previous=1
        self.high_water=0

    def flags(self):
        r=getattr(self.e,'receiver',None)
        return 0 if r is None else (len(r.fifo) | int(self.e.receiver_enabled)<<2 |
            int(r.framing_error)<<3 | int(r.overrun)<<4 | int(self.e.engine_owns_rx)<<5)

    def tick(self,pin=4,*,reset=False,op=None,size=0,data=0,response=0,action=None):
        e=self.e
        row=e.tick(pin,reset=reset,stop=op==1)
        if action: action()
        vals=(int(reset),pin,int(op is not None),op or 0,size,data,response,
            e.uio_out,e.uio_oe,int(e.running),e.trap_code or e.fault,e.pc,
            e.rx_shift,e.tx_shift,self.flags(),getattr(e,'recovery_timeout',3000),getattr(e,'rx_parity',0))
        self.file.write(' '.join(f'{int(v):x}' for v in vals)+'\n')
        self.rows+=1
        self.high_water=max(self.high_water,self.flags()&3)
        if self.collect:
            # Decoder sees only driven TX, with a pull-up when released.
            level=(e.uio_out>>1)&1 if e.uio_oe&2 else 1
            if self.due is None and self.previous==1 and level==0:
                self.due=e.cycle+87
                self.slot=self.decoded=0
            if e.cycle==self.due:
                if self.slot==0: assert level==0
                elif self.slot==9:
                    assert level==1,'bad reply stop'
                    self.replies.append(self.decoded)
                    self.due=None
                else: self.decoded|=level<<(self.slot-1)
                if self.due is not None:self.due+=174
                self.slot+=1
            self.previous=level
        return row

    def cmd(self,op,size=0,data=0,response=0,action=None):
        self.tick(op=op,size=size,data=data,response=response,action=action)

    def setup(self,words,*,owner=True,timeout=3000,select=True,receiver=True,reference=None):
        self.collect=False
        self.due=None
        self.previous=1
        self.e=(reference or (ReuseRecoveryEngine if select else Engine))()
        e=self.e
        self.tick(reset=True)
        self.cmd(0x0c,response=0x0002010700000000)
        if select:
            self.cmd(0x0d,4,10<<16|64)
            self.cmd(0x12,2,timeout,action=lambda:setattr(e,'recovery_timeout',timeout))
            self.cmd(0x0c,response=0x0002020700000000)
        self.cmd(2,1,len(words),action=lambda:e.begin_load(len(words)))
        for w in words:self.cmd(3,3,w,action=lambda w=w:e.write_word(w))
        self.cmd(4,action=e.commit_load)
        if select and receiver:
            self.cmd(0x11,1,int(owner),action=lambda:setattr(e,'engine_owns_rx',owner))
            self.cmd(0x0e,3,174<<8|0xf5,action=lambda:e.configure_receiver(engine_owner=owner))
        return e

    def idle(self,n):
        for _ in range(n):self.tick()

    def send(self,values,bad=-1,gap=0):
        for i,v in enumerate(values):
            for b in frame(v,good_stop=i!=bad):self.tick(b<<2)
        self.idle(gap)

    def episode(self,name,words,groups,expected):
        start=self.rows
        e=self.setup(words)
        self.cmd(6,action=e.start)
        self.collect=True
        self.replies=[]
        self.high_water=0
        self.idle(20)
        for values,bad,gap in groups:self.send(values,bad,gap)
        self.idle(4500)
        assert self.replies==expected,(name,self.replies[:12],expected[:12])
        assert not e.fault and not e.receiver.overrun,name
        self.cases.append(dict(name=name,cycles=self.rows-start,replies=len(expected),
            fifo_high_water=self.high_water))


def vectors(path):
    v=Vectors(path)
    try:
        words=assemble((ROOT/'programs/packet_uart_reply.asm').read_text(encoding='utf-8'),isa=2)
        assessed,_,_=exchange_program(reuse=True,recover=True)
        assert len(words)==35 and words==assessed
        assert assemble(disassemble(words,isa=2),isa=2)==words
        groups=[([0xA5,1,p,1^p],-1,0) for p in range(256)]
        v.episode('all_256_payloads_back_to_back',words,groups,[b for p in range(256) for b in (p,1^p)])
        bad=[]
        for field in (1,2,3):
            for bit in range(8):
                p=[0xA5,1,0x96,0x97]
                p[field]^=1<<bit
                bad.append((p,-1,2500))
        bad.append(([0xA5,1,0,1],-1,0))
        v.episode('all_field_bit_positions_rejected_then_valid',words,bad,[0,1])
        for n in (1,2,3):
            v.episode(f'truncated_{n}_autonomous_recovery',words,
                [([0xA5,1,0][:n],-1,5000),([0xA5,1,255,254],-1,0)],[255,254])
        for bad_index in range(4):
            v.episode(f'bad_stop_{bad_index}_autonomous_recovery',words,
                [([0xA5,1,0,1],bad_index,5000),([0xA5,1,0x96,0x97],-1,0)],[0x96,0x97])
        v.episode('idle_boundary_no_timeout',words,[([],-1,2500),([0xA5,1,0,1],-1,0)],[0,1])
        v.episode('wrong_header_and_unknown_command',words,
            [([0x5A,1,0,1],-1,2500),([0xA5,0x80,0,0x80],-1,2500),([0xA5,1,255,254],-1,0)],[255,254])

        # Cover every immediate literal using actual host writes, without
        # force/deposit into RTL state. All RX values occur in the UART workload.
        start=v.rows
        for imm in range(256):
            kernel=assemble(f'CLEAR_RX\nXOR_RX_IMM {imm}\nMOV_RX_TX\nXOR_RX_IMM {imm}\nBR_TX_RX done\nHALT\ndone: HALT',isa=2)
            e=v.setup(kernel,receiver=False)
            v.cmd(6,action=e.start)
            v.idle(9)
            assert e.rx_shift==0 and e.tx_shift==imm and not e.fault
            assert e.pc==(6 if imm==0 else 5)
        v.cases.append(dict(name='all_256_immediates_and_equal_unequal_branches',cycles=v.rows-start))

        # Existing packed parity is independent of the new byte operations.
        start=v.rows
        kernel=assemble('OE 8,8\nSERIAL P3,-,P2,1,MSB,0,FIFO,CAPTURE\nXOR_RX_IMM 1\nMOV_RX_TX\nRX_DISCARD\nHALT',isa=2)
        e=v.setup(kernel)
        v.cmd(6,action=e.start);v.idle(30)
        assert e.rx_parity==1 and not e.fault and e.rx_shift==0 and e.tx_shift==0
        v.cases.append(dict(name='packet_ops_preserve_packed_parity',cycles=v.rows-start))

        # On the discard edge the synchronized pin is still high; it becomes
        # low on the very next edge. Losing idle qualification would miss this byte.
        start=v.rows
        e=v.setup([RX_DISCARD,RX_OR|64|3<<8,0,0xF00001])
        v.idle(20)
        waveform=frame(0x69)
        v.tick(0,op=6,action=e.start)
        v.tick(0)
        for level in waveform[2:]:v.tick(level<<2)
        v.idle(5)
        assert not e.fault and not e.running and e.rx_shift==0x69
        v.cases.append(dict(name='discard_idle_then_immediate_start',cycles=v.rows-start))

        # Reserved bits must not alias a packet instruction; accumulator trial
        # words also remain unsupported in the selected zero-register extension.
        invalid=[0xE0000A,0xE0001A,0xE0002A,0xE1003A,0xE0404A,0xE0008E,0xE0011E]
        start=v.rows
        for word in invalid:
            e=v.setup([word,0],reference=AutonomousEngine)
            v.cmd(6,action=e.start);v.tick()
            assert int(e.fault)==1
        # v1 selection rejects every new operation even in an enabled build.
        for word in (0xE0013A,0xE0014A,0xE0010E,0xE0001E):
            e=v.setup([word,0],select=False)
            v.cmd(6,action=e.start);v.tick()
            assert int(e.fault)==1
        v.cases.append(dict(name='reserved_words_and_v1_rejection',cycles=v.rows-start))

        # Receive/discard require exclusive ownership and an enabled profile.
        start=v.rows
        for word in (RX_OR|2<<8,RX_DISCARD):
            for receiver,owner in ((False,True),(True,False)):
                e=v.setup([word,0,0],receiver=receiver,owner=owner)
                v.cmd(6,action=e.start);v.tick()
                assert int(e.fault)==1
        v.cases.append(dict(name='owner_enable_guards',cycles=v.rows-start))

        # Taken-only target validation for both comparison and failure branches.
        start=v.rows
        for equal in (False,True):
            w=assemble('LOAD_TX 0\nHALT\nHALT',isa=2)
            w[0]=0xC00000 if equal else 0xC00001
            w[1]=0xE03F4A
            e=v.setup(w);v.cmd(6,action=e.start);v.idle(3)
            assert int(e.fault)==(2 if equal else 0)
        e=v.setup([RX_OR|63<<8,0],timeout=1)
        v.cmd(6,action=e.start);v.tick()
        assert int(e.fault)==2
        v.cases.append(dict(name='branch_range_only_when_taken',cycles=v.rows-start))

        # Queue completion and GET coincide, with empty or full pre-edge FIFO.
        for queued,timeout in ((0,3000),(2,3000),(0,3),(0,4)):
            start=v.rows
            e=v.setup([RX_OR|2<<8,0,0],timeout=timeout)
            v.idle(20)
            for p in range(queued):v.send([0x11+p])
            for level in frame(0x69)[:9*174]:v.tick(level<<2)
            offset=4 if timeout in (3,4) else 2
            while e.cycle<e.receiver.due-offset:v.tick()
            v.cmd(6,action=e.start)
            if timeout in (3,4):v.idle(2)
            v.tick()
            if timeout==3:
                assert e.pc==2 and list(e.receiver.fifo)==[0x69] and not e.fault
            elif queued:
                assert e.pc==1 and list(e.receiver.fifo)==[0x12,0x69] and e.rx_shift==0x11
            else:
                assert e.pc==0 and list(e.receiver.fifo)==[0x69]
                v.tick()
                assert e.pc==1 and e.rx_shift==0x69 and not e.fault
            v.cases.append(dict(name=f'fifo_coincidence_{queued}_timeout_{timeout}',cycles=v.rows-start))

        # Sticky errors precede queued data; discard clears only receive state.
        for framing in (False,True):
            start=v.rows
            e=v.setup([RX_OR|2<<8,0,RX_DISCARD,RX_OR|64|2<<8,0])
            v.idle(20)
            v.send([0x11,0x22,0x33],bad=2 if framing else -1)
            assert e.receiver.framing_error if framing else e.receiver.overrun
            v.cmd(6,action=e.start);v.tick()
            assert e.pc==2 and len(e.receiver.fifo)==2 and e.rx_shift==0
            v.tick()
            assert e.pc==3 and not e.receiver.fifo and not e.receiver.overrun and not e.receiver.framing_error
            v.send([0x69]);v.idle(4)
            assert not e.fault and not e.running and e.rx_shift==0x69
            v.cases.append(dict(name='sticky_framing_discard' if framing else 'sticky_overrun_discard',cycles=v.rows-start))

        # Host validation, timeout bounds, retention, STOP and reset priorities.
        start=v.rows
        for timeout in (1,3,65535):
            e=v.setup([RX_OR|2<<8,0,0],timeout=timeout)
            v.cmd(0x12,1,1,response=2<<56)
            v.cmd(0x12,2,0,response=4<<56)
            v.cmd(6,action=e.start)
            v.cmd(0x12,2,7,response=3<<56)
            v.cmd(0x10,response=3<<56)
            # STOP suppresses an in-flight receive/failure instruction.
            v.cmd(1)
            assert not e.running and not v.flags()
            v.cmd(9,action=e.clear)
            assert e.recovery_timeout==timeout
        e=v.setup([RX_OR|2<<8,0,0],timeout=65535)
        v.cmd(6,action=e.start)
        v.idle(65534)
        assert e.pc==0
        v.tick();assert e.pc==2 and not e.fault
        v.tick(reset=True)
        assert e.recovery_timeout==3000 and not v.flags() and not e.running
        v.cases.append(dict(name='timeout_config_stop_clear_reset_and_maximum_count',cycles=v.rows-start))
        return dict(cycles=v.rows,cases=v.cases,program_words=len(words))
    finally:v.file.close()
