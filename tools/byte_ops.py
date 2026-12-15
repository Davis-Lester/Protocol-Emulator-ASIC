"""Encoding contract for the opt-in byte/CRC16 extension (capability bit 3)."""
BYTE_TAG=0xE0005A
BYTE_NAMES=('COUNT_RX','BR_RX_GT_CAP','BR_COUNT_ZERO','COUNT_DEC','BUF_APPEND_RX',
    'BUF_REWIND','BR_BUF_END','BUF_READ_RX','LEN_TX','CRC_INIT','CRC_FEED',
    'CRC_STEP','CRC_TX','CALL','RET','CRC_FEED_IMM')
BYTE_TARGETS=frozenset(('BR_RX_GT_CAP','BR_COUNT_ZERO','BR_BUF_END','CALL'))
BYTE_ARGS=BYTE_TARGETS|{'CRC_INIT','CRC_FEED','CRC_TX','CRC_FEED_IMM'}
def byte_limit(name):
    if name in BYTE_TARGETS:return 63
    if name=='CRC_FEED_IMM':return 255
    if name=='CRC_FEED':return 2
    return 1 if name in ('CRC_INIT','CRC_TX') else 0
def encode_byte(name,arg=0):
    if name not in BYTE_NAMES or type(arg) is not int or not 0<=arg<=byte_limit(name):
        raise ValueError('Invalid byte/CRC operand')
    return BYTE_TAG|(BYTE_NAMES.index(name)<<16)|(arg<<8)
def decode_byte(word):
    if type(word) is not int or not 0<=word<=0xffffff or word&0xf000ff!=BYTE_TAG:
        raise ValueError('Invalid byte/CRC instruction')
    name=BYTE_NAMES[(word>>16)&15];arg=(word>>8)&255
    if arg>byte_limit(name):raise ValueError('Reserved byte/CRC operand')
    return name,arg
