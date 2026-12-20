"""Autonomous TX v2 encoding and stopped-only host configuration."""
from tools.spi_host import command
TX_TAG=0xE0006A
TX_NAMES=('TX_PUT','TX_RX','TX_IMM','TX_DRAIN')

def encode_tx(name,arg=0):
    if name not in TX_NAMES or type(arg) is not int or not 0<=arg<=(255 if name=='TX_IMM' else 0):raise ValueError('Invalid autonomous TX operand')
    return TX_TAG|(TX_NAMES.index(name)<<16)|(arg<<8)

def decode_tx(word):
    if type(word) is not int or not 0<=word<=0xffffff or word&0xf000ff!=TX_TAG:raise ValueError('Invalid TX instruction')
    kind=(word>>16)&15;arg=(word>>8)&255
    if kind>=4 or (kind!=2 and arg):raise ValueError('Reserved TX encoding')
    return TX_NAMES[kind],arg

def configuration(*,pin=1,owner='engine',width=8,parity='none',stop_bits=1,msb=False,idle=1,bit_ticks=174,gap=0,timeout=0):
    for name,value,lo,hi in [('pin',pin,0,7),('width',width,5,8),('stop_bits',stop_bits,1,2),('idle',idle,0,1),('bit_ticks',bit_ticks,4,65535),('gap',gap,0,65535),('timeout',timeout,0,65535)]:
        if type(value) is not int or not lo<=value<=hi:raise ValueError('Invalid '+name)
    if owner not in ('host','engine') or parity not in ('none','even','odd') or type(msb) is not bool:raise ValueError('Invalid TX flags')
    flags=pin|(8 if owner=='engine' else 0)|(16 if msb else 0)|(idle<<5)|((stop_bits-1)<<6)
    return bytes([1,flags,width,('none','even','odd').index(parity)])+bit_ticks.to_bytes(2,'little')+gap.to_bytes(2,'little')+timeout.to_bytes(2,'little')

def configure(exchange,record):
    record=bytes(record)
    if len(record)!=10 or record[0]!=1 or record[1]&128:raise ValueError('Invalid TX record')
    # Validate every field before any host transaction.
    f=record[1]
    if record[3]>2:raise ValueError('Invalid parity')
    checked=configuration(pin=f&7,owner='engine' if f&8 else 'host',width=record[2],parity=('none','even','odd')[record[3]],stop_bits=1+((f>>6)&1),msb=bool(f&16),idle=(f>>5)&1,bit_ticks=int.from_bytes(record[4:6],'little'),gap=int.from_bytes(record[6:8],'little'),timeout=int.from_bytes(record[8:10],'little'))
    if checked!=record:raise ValueError('Invalid TX record')
    _,features=command(exchange,12,read=2)
    if features&0x11!=0x11:raise OSError('Autonomous TX capability unavailable')
    command(exchange,0x13,record[:4]);command(exchange,0x14,record[4:8]);command(exchange,0x15,record[8:])

def disable(exchange):command(exchange,0x16)

def status(exchange):
    flags,count,capacity,pin=command(exchange,0x17,read=4)
    return dict(configured=bool(flags&1),owner='engine' if flags&2 else 'host',busy=bool(flags&4),full=bool(flags&8),count=count,capacity=capacity,pin=pin)
