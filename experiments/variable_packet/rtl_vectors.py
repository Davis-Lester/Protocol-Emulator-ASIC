"""Cycle vectors from the frozen encoded model, independently checked UART bytes."""
from pathlib import Path
from experiments.serial_rx.packet_rtl_vectors import Vectors
from experiments.variable_packet.byte_isa import ByteEngine, compile_source, encode, TAG
from experiments.variable_packet.study import frame
from tools.assembler import assemble

ROOT=Path(__file__).resolve().parents[2]
class Writer:
    def __init__(self,stream,owner):self.stream,self.owner=stream,owner
    def write(self,text):
        e=self.owner.e
        values=(e.saved_length,e.remaining,e.cursor,e.valid_count,e.crc,e.crc_left,
            int(e.return_pc is not None),e.return_pc or 0,
            sum(b<<(i*8) for i,b in enumerate(e.storage)))
        self.stream.write(text.rstrip()+' '+' '.join(f'{v:x}' for v in values)+'\n')
    def close(self):self.stream.close()
class ByteVectors(Vectors):
    def __init__(self,path):
        super().__init__(path);self.file=Writer(self.file,self)
    def setup(self,words,**kwargs):
        select=kwargs.get('select',True)
        return super().setup(words,reference=lambda:ByteEngine(enabled=select),**kwargs)
    def cmd(self,op,size=0,data=0,response=0,action=None):
        if op==12:response|=8<<32
        return super().cmd(op,size,data,response,action)
    def episode(self,name,words,groups,expected):
        start=self.rows;e=self.setup(words);self.cmd(6,action=e.start)
        self.collect=True;self.replies=[];self.high_water=0;self.idle(20)
        for values,bad,gap in groups:self.send(values,bad,gap)
        self.idle(45000)
        assert self.replies==expected,(name,self.replies,expected)
        assert not e.fault and e.running and e.return_pc is None
        self.cases.append(dict(name=name,cycles=self.rows-start,replies=len(expected),fifo_high_water=self.high_water))

def vectors(path,*,directed_only=False):
    v=ByteVectors(path)
    try:
        words,labels=compile_source((ROOT/'experiments/variable_packet/crc16_reply.asm').read_text())
        assert len(words)==59
        if not directed_only:
            for n in range(17):
                req=frame([(i*73+n)&255 for i in range(n)],'crc16')
                v.episode('length_'+str(n),words,[(req,-1,0)],[0x5a,*req[1:]])
            req=frame([0,0xa5,255],'crc16');reply=[0x5a,*req[1:]]
            for n in range(1,len(req)):
                v.episode('truncated_'+str(n),words,[(req[:n],-1,8000),(req,-1,0)],reply)
            for n in range(len(req)):
                v.episode('bad_stop_'+str(n),words,[(req,n,8000),(req,-1,0)],reply)
            for n in (17,255):v.episode('bad_length_'+str(n),words,[(frame([],'crc16',length=n),-1,8000),(req,-1,0)],reply)
            for n in (-1,-2):
                bad=req.copy();bad[n]^=1
                v.episode('bad_crc_'+str(n),words,[(bad,-1,8000),(req,-1,0)],reply)
            v.episode('bad_command',words,[(frame([],'crc16',command=2),-1,8000),(req,-1,0)],reply)
            groups=[];expected=[]
            for data in ([0]*16,[255]*16,[165]*16,[]):
                request=frame(data,'crc16');groups.append((request,-1,45000));expected.extend([0x5a,*request[1:]])
            v.episode('boundary_repeated',words,groups,expected)
        # All 4096 op/operand combinations, loaded via actual host commands.
        start=v.rows
        for kind in range(16):
            for arg in range(256):
                e=v.setup([TAG|kind<<16|arg<<8,0]);v.cmd(6,action=e.start);v.idle(10)
        v.cases.append(dict(name='all_4096_operands',cycles=v.rows-start))
        # Guarded storage, loops, CRC state and calls using instructions only.
        kernels=[
            'XOR_RX_IMM 16\nCOUNT_RX\n'+('BUF_APPEND_RX\nCOUNT_DEC\n'*16)+'BUF_REWIND\n'+('BUF_READ_RX\n'*16)+'BUF_READ_RX\nHALT',
            'COUNT_DEC\nHALT','RET\nHALT','XOR_RX_IMM 17\nCOUNT_RX\nHALT',
            'CALL nested\nnested:\nCALL finish\nfinish:\nHALT',
            'CALL uart\nHALT\nuart:\nRET',
            'CRC_INIT 1\nCRC_FEED_IMM 49\nCRC_STEP\nCRC_TX 0\nCRC_TX 1\nHALT',
            'JMP last\nlast:\nCALL 0',
            'XOR_RX_IMM 1\nCOUNT_RX\nBR_COUNT_ZERO 63\nHALT',
            'BR_COUNT_ZERO 63\nHALT',
            'BR_BUF_END 63\nHALT','XOR_RX_IMM 17\nBR_RX_GT_CAP 63\nHALT',
            'CRC_INIT 1\nCRC_FEED 2\nCRC_STEP\nHALT']
        # Public assembler intentionally disallows out-of-image targets. Raw
        # target cases patch a valid target after assembling the legal source.
        for i,source in enumerate(kernels):
            source=source.replace(' 63',' 0');kernel,unused=compile_source(source)
            if i in (8,9,10,11):
                at=2 if i==8 else 0 if i in (9,10) else 1;kernel[at]=(kernel[at]&0xff00ff)|(63<<8)
            e=v.setup(kernel);v.cmd(6,action=e.start);v.idle(100)
        # Six-bit return address maximum, and rejection of return PC 64.
        for kernel in ([0x50003e,encode('RET')]+[0]*60+[encode('CALL',1),0],
                       [0x50003f]+[0]*62+[encode('CALL',1)]):
            assert len(kernel)==64
            e=v.setup(kernel);v.cmd(6,action=e.start);v.idle(8)
        kernel,_=compile_source('CRC_INIT 1\nCRC_FEED_IMM 165\nCRC_STEP\nHALT')
        for receiver,owner in ((False,True),(True,False)):
            e=v.setup(kernel,receiver=receiver,owner=owner);v.cmd(6,action=e.start);v.idle(15)
        # Seed/source coverage, with cycle-accurate CRC values and no deposits.
        for seed in (0,1):
            for value in range(256):
                kernel,_=compile_source(f'CRC_INIT {seed}\nCRC_FEED_IMM {value}\nCRC_STEP\nCRC_TX 0\nCRC_TX 1\nHALT')
                e=v.setup(kernel);v.cmd(6,action=e.start);v.idle(15)
        for source in (0,1,2):
            kernel,_=compile_source(f'XOR_RX_IMM 16\nCOUNT_RX\nLOAD_TX 90\nCRC_INIT 1\nCRC_FEED {source}\nCRC_STEP\nHALT')
            e=v.setup(kernel);v.cmd(6,action=e.start);v.idle(20)
        for edge in range(8):
            kernel,_=compile_source('CRC_INIT 1\nCRC_STEP\nHALT')
            e=v.setup(kernel);v.cmd(6,action=e.start);v.idle(1+edge)
            v.cmd(1);v.cmd(9,action=e.clear)
            e=v.setup(kernel);v.cmd(6,action=e.start);v.idle(1+edge);v.tick(reset=True)
        # Complete a byte, and then overrun a full FIFO, during CRC_STEP.
        # Delays align the real timed receiver's stop-center sample with the
        # fourth CRC update edge. No RTL receiver state is forced.
        for frames,delay in ((1,1671),(3,5151)):
            kernel,_=compile_source(f'CRC_INIT 1\nDELAY {delay}\nCRC_STEP\nRX_OR recover\nHALT\nrecover:\nRX_DISCARD\nHALT')
            e=v.setup(kernel);v.cmd(6,action=e.start);v.idle(20)
            v.send([0x69]*frames);v.idle(5)
            assert not e.fault and not e.running
            if frames==1:assert e.rx_shift==0x69
            else:assert not e.receiver.overrun and not e.receiver.fifo
        # STOP coincident with completion during CRC suppresses both updates.
        from experiments.serial_rx.autonomous import frame as uart_frame
        kernel,_=compile_source('CRC_INIT 1\nDELAY 1671\nCRC_STEP\nHALT')
        e=v.setup(kernel);v.cmd(6,action=e.start);began=e.cycle;v.idle(20)
        for level in uart_frame(0x69):
            if e.cycle-began==1675:v.tick(level<<2,op=1)
            else:v.tick(level<<2)
        assert not e.running and e.crc==0 and not e.receiver_enabled and not e.receiver.fifo
        for word in (encode('COUNT_RX'),encode('CRC_STEP'),encode('CALL',0)):
            e=v.setup([word,0],select=False);v.cmd(6,action=e.start);v.idle(3)
        v.cases.append(dict(name='bounds_crc_sources_stop_reset_and_v1',cycles=v.rows-start))
        return dict(cycles=v.rows,cases=v.cases,program_words=59,verification='Post-edge model comparison and independent UART oracle; no RTL model state injection')
    finally:v.file.close()
