"""Opt-in queued transfer encodings and atomic stopped-only profile loading."""
from tools.spi_host import command

CAPABILITY_PROPOSAL=1<<5
TAG=0xE0007A
BR_TAG=0xE0008A
NAMES=('XFER_PUT','XFER_RX','XFER_IMM','XFER_POP','XFER_COUNT','XFER_DRAIN','EVENT_WAIT','EVENT_ACK','EVENT_TIMEOUT')
RX_READY,TX_SPACE,IDLE,TIMEOUT,ERROR,UART_RX=1,2,4,8,16,32

def encode(name,arg=0,target=0):
    if type(arg) is not int or type(target) is not int:raise ValueError('integer operands')
    # The branch uses all 12 payload bits for mask and target, leaving no subopcode.
    if name=='BR_EVENT':
        if not 1<=arg<=63 or not 0<=target<64:raise ValueError('branch fields')
        return BR_TAG|(arg<<14)|(target<<8)
    if name not in NAMES or target:raise ValueError('operation')
    limit=255 if name in ('XFER_IMM','EVENT_TIMEOUT') else 3 if name=='XFER_COUNT' else 63 if name=='EVENT_WAIT' else 24 if name=='EVENT_ACK' else 0
    if not 0<=arg<=limit or (name=='EVENT_WAIT' and not arg) or (name=='EVENT_ACK' and arg&~24):raise ValueError('reserved operand')
    return TAG|(NAMES.index(name)<<16)|(arg<<8)

def decode(word):
    if type(word) is not int or not 0<=word<=0xffffff:raise ValueError('word')
    tag=word&0xf000ff
    if tag==BR_TAG:
        arg=(word>>14)&63;target=(word>>8)&63;name='BR_EVENT'
    elif tag==TAG:
        op=(word>>16)&15
        if op>=len(NAMES):raise ValueError('reserved operation')
        name=NAMES[op];arg=(word>>8)&255;target=0
    else:raise ValueError('tag')
    if encode(name,arg,target)!=word:raise ValueError('noncanonical encoding')
    return name,arg,target


def configuration(*,clock=3,tx=4,rx=5,cs=6,half_period=10,mode=0,msb=True,owner='engine',timeout=0):
    pins=(clock,tx,rx,cs)
    if any(type(p) is not int or not 0<=p<8 for p in pins) or len(set(pins))!=4:raise ValueError('pins')
    if type(mode) is not int or not 0<=mode<4 or type(msb) is not bool or owner not in ('host','engine'):raise ValueError('flags')
    if type(half_period) is not int or not 3<=half_period<=65535 or type(timeout) is not int or not 0<=timeout<=65535:raise ValueError('timing')
    return bytes([1,clock|(tx<<3),rx|(cs<<3),mode|(msb<<2)|((owner=='engine')<<3)])+half_period.to_bytes(2,'little')+timeout.to_bytes(2,'little')+bytes([8,8])

def configure(exchange,record):
    record=bytes(record)
    if len(record)!=10 or record[0]!=1 or record[1]&0xc0 or record[2]&0xc0 or record[3]&0xf0 or record[8:]!=bytes([8,8]):raise ValueError('profile')
    checked=configuration(clock=record[1]&7,tx=record[1]>>3,rx=record[2]&7,cs=record[2]>>3,mode=record[3]&3,msb=bool(record[3]&4),owner='engine' if record[3]&8 else 'host',half_period=int.from_bytes(record[4:6],'little'),timeout=int.from_bytes(record[6:8],'little'))
    if checked!=record:raise ValueError('noncanonical profile')
    _,features=command(exchange,12,read=2)
    if not features&32:raise OSError('Queued transfer unavailable')
    command(exchange,0x18,record[:4]);command(exchange,0x19,record[4:8]);command(exchange,0x1a,record[8:])

def disable(exchange):command(exchange,0x1b)
def status(exchange):
    flags,pending,completed,busy=command(exchange,0x1c,read=4)
    return dict(configured=bool(flags&1),owner='engine' if flags&2 else 'host',pending=pending,completed=completed,busy=bool(busy&1),timeout_reason=(busy>>1)&7)
def put(exchange,values):
    values=tuple(values)
    if not 1<=len(values)<=4 or any(type(v) is not int or not 0<=v<256 for v in values):raise ValueError('burst')
    command(exchange,0x1d,bytes(values))
def pop(exchange,count=1):
    if type(count) is not int or not 1<=count<=4:raise ValueError('count')
    return command(exchange,0x1e,bytes([count]),read=count)
