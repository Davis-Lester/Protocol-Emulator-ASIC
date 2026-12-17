"""Private byte/CRC extension. No public ISA/RTL support is implied."""
from experiments.serial_rx.packet_contract_checks import ReuseRecoveryEngine
from model.engine import Fault
from tools.assembler import assemble, disassemble

NAMES=('COUNT_RX','BR_RX_GT_CAP','BR_COUNT_ZERO','COUNT_DEC','BUF_APPEND_RX',
       'BUF_REWIND','BR_BUF_END','BUF_READ_RX','LEN_TX','CRC_INIT','CRC_FEED',
       'CRC_STEP','CRC_TX','CALL','RET','CRC_FEED_IMM')
TARGETS={'BR_RX_GT_CAP','BR_COUNT_ZERO','BR_BUF_END','CALL'}
LIMITS={n:63 if n in TARGETS else 255 if n=='CRC_FEED_IMM' else 2 if n=='CRC_FEED'
        else 1 if n in ('CRC_INIT','CRC_TX') else 0 for n in NAMES}
ARGS=TARGETS|{'CRC_INIT','CRC_FEED','CRC_TX','CRC_FEED_IMM'}
TAG=0xE0005A

def encode(name,arg=0):
    if name not in NAMES or type(arg) is not int or not 0<=arg<=LIMITS[name]:
        raise ValueError('Invalid private instruction operand')
    return TAG | NAMES.index(name)<<16 | arg<<8

def decode(word):
    if type(word) is not int or not 0<=word<1<<24 or word&0xF000FF!=TAG:
        raise ValueError('Not a private byte instruction')
    name=NAMES[(word>>16)&15];arg=(word>>8)&255
    if arg>LIMITS[name]:raise ValueError('Reserved operand bits/value')
    return name,arg

def compile_source(source):
    lines=[];labels={};pc=0
    for raw in source.splitlines():
        line=raw.split(';',1)[0].strip()
        if not line:continue
        if line.endswith(':'):
            name=line[:-1]
            if name in labels:raise ValueError('Duplicate label')
            labels[name]=pc
        else:pc+=1
        lines.append(line)
    if not 1<=pc<=64:raise ValueError(f'Program has {pc} words, limit 64')
    translated=[];patches={};pc=0
    for line in lines:
        if line.endswith(':'):translated.append(line);continue
        parts=line.replace(',',' ').split();name=parts[0]
        if name in NAMES:
            if len(parts)!=(2 if name in ARGS else 1):raise ValueError('Operand count')
            token=parts[1] if len(parts)==2 else '0'
            arg=labels[token] if name in TARGETS and token in labels else int(token,0)
            patches[pc]=encode(name,arg);translated.append('CLEAR_RX')
        else:translated.append(line)
        pc+=1
    words=assemble('\n'.join(translated),isa=2)
    for pc,word in patches.items():
        name,arg=decode(word)
        if name in TARGETS and arg>=len(words):raise ValueError('Private branch target outside image')
        words[pc]=word
    return words,labels

def disassemble_private(words):
    words=list(words)
    public=[0xE00000 if w&0xF000FF==TAG else w for w in words]
    lines=disassemble(public,isa=2).splitlines()
    for i,word in enumerate(words):
        if word&0xF000FF==TAG:
            name,arg=decode(word);lines[i]=name+(f' {arg}' if name in ARGS else '')
    return '\n'.join(lines)+'\n'

class ByteEngine(ReuseRecoveryEngine):
    def __init__(self,*,enabled=True):
        self.byte_enabled=enabled
        super().__init__()
    def _clear_bytes(self):
        self.saved_length=self.remaining=self.cursor=self.valid_count=0
        self.crc=self.crc_left=0
        self.return_pc=None
    def reset(self):
        super().reset();self.storage=[0]*16;self._clear_bytes()
    def start(self):
        super().start();self._clear_bytes()
    def stop(self):
        super().stop();self._clear_bytes()
    def clear(self):
        super().clear();self._clear_bytes()
    def trap(self,code):
        self._fail(Fault.PROGRAM_TRAP,code);return False
    def _execute(self,word,pins):
        if word&0xF000FF!=TAG:return super()._execute(word,pins)
        try:
            name,arg=decode(word)
            if not self.byte_enabled:raise ValueError('Extension disabled')
        except ValueError:
            self._fail(Fault.ILLEGAL_INSTRUCTION);return False
        if name=='COUNT_RX':
            if self.rx_shift>16:return self.trap(0x94)
            self.saved_length=self.remaining=self.rx_shift;self.cursor=self.valid_count=0
        elif name=='BR_RX_GT_CAP':
            if self.rx_shift>16:return self._branch(arg)
        elif name=='BR_COUNT_ZERO':
            if self.remaining==0:return self._branch(arg)
        elif name=='COUNT_DEC':
            if self.remaining==0:return self.trap(0x91)
            self.remaining-=1
        elif name=='BUF_APPEND_RX':
            if self.valid_count>=self.saved_length or self.valid_count>=16:return self.trap(0x90)
            self.storage[self.valid_count]=self.rx_shift;self.valid_count+=1
        elif name=='BUF_REWIND':self.cursor=0
        elif name=='BR_BUF_END':
            if self.cursor==self.valid_count:return self._branch(arg)
        elif name=='BUF_READ_RX':
            if self.cursor>=self.valid_count:return self.trap(0x90)
            self.rx_shift=self.storage[self.cursor];self.cursor+=1
        elif name=='LEN_TX':self.tx_shift=self.saved_length
        elif name=='CRC_INIT':self.crc=0xffff if arg else 0
        elif name=='CRC_FEED':
            value=(self.rx_shift,self.saved_length,self.tx_shift)[arg];self.crc^=value<<8
        elif name=='CRC_FEED_IMM':self.crc^=arg<<8
        elif name=='CRC_STEP':
            if self.crc_left==0:self.crc_left=8
            self.crc=((self.crc<<1)^ (0x1021 if self.crc&0x8000 else 0))&0xffff
            self.crc_left-=1
            if self.crc_left:return False
        elif name=='CRC_TX':self.tx_shift=(self.crc>>(8 if arg==0 else 0))&255
        elif name=='CALL':
            if self.return_pc is not None:return self.trap(0x92)
            if arg>=self.word_count or self.pc+1>=self.word_count:
                self._fail(Fault.PC_RANGE);return False
            self.return_pc=self.pc+1;return self._branch(arg)
        elif name=='RET':
            if self.return_pc is None:return self.trap(0x93)
            target=self.return_pc
            if target>=self.word_count:
                self._fail(Fault.PC_RANGE);return False
            self.return_pc=None;return self._branch(target)
        self.pc+=1;return True
