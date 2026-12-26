"""Real host frames plus an independent edge oracle for two storage policies."""
from experiments.minimal_delay.model import compile_image, image
from experiments.seven.oracle import check
from experiments.store_wire.host import Host

SAMPLES = [0x123456, 0xffffff, 0, 0xabcdef, 0x801122]
PIXELS = bytes((i*73+17)%256 for i in range(15))


def pixels(staged):
    # The 34-word staged and 23-word direct images from the storage study.
    prefix = ['CLEAR_RX','XOR_RX_IMM 15','COUNT_RX','fill:','GET_TX 0','LOOP 8',
              'transfer:','FOLD 0','DJNZ transfer','BUF_APPEND_RX','COUNT_DEC',
              'BR_COUNT_ZERO ready','JMP fill','ready:'] if staged else []
    bit = ['OUT 1,1','DELAY 15','TXBIT P0,MSB','DELAY 29','OUT 1,0']
    return compile_image('\n'.join(prefix+['OE 1,1','DELAY 15000','again:','BUF_REWIND',
        'byte:','BUF_READ_RX','MOV_RX_TX','LOOP 7','bit:']+bit+
        ['DELAY 15','DJNZ bit']+bit+['DELAY 11','BR_BUF_END latch','JMP byte',
                                     'latch:','DELAY 15000','JMP again']))


class Frames:
    def __init__(self, enabled):
        self.rows = []
        self.windows = {}
        self.cadence = []
        self.h = 8
        self.flags = 255 if enabled else 127
        self.version = 1
        self.host = Host(self.exchange)

    def add(self, tag, bits=0, request=0, data=0, expected=0):
        self.rows.append(f'{tag} {self.h} {bits} {request} {data:x} {expected:x}')
        return len(self.rows)

    def command(self, op, data=b'', status=0, reply=b'', cut=None):
        if op==13 and not status and cut is None:
            self.version=2
        req = bytes([op,len(data)])+data
        ack = bytes([status,len(reply)])+reply
        bits = len(req)*8
        if cut is not None:
            return self.add(0,cut,bits,int.from_bytes(req,'big') >> (bits-cut))
        return self.add(0,bits+8*len(ack),bits,int.from_bytes(req+bytes(len(ack)),'big'),
                        int.from_bytes(ack,'big'))

    def exchange(self, frame):
        op = frame[0]
        reply = bytes([self.version,self.flags]) if op==12 else b''
        assert frame[2+frame[1]:] == bytes(2+len(reply))
        self.command(op,frame[2:2+frame[1]],reply=reply)
        return bytes(2+frame[1])+bytes([0,len(reply)])+reply

    def state(self, owner=0, n=0, filled=None):
        self.command(39, reply=bytes([owner,n,n if filled is None else filled]))

    def install(self, code):
        if self.flags==255:
            self.host.install(code)
        else:
            # FOLD-only control uses the same legacy loader without bit 7.
            self.command(1)
            self.command(9)
            self.command(13,bytes.fromhex('000a0040'))
            self.command(2,bytes([len(code)]))
            for word in code:
                self.command(3,word.to_bytes(3,'big'))
            self.command(4)

    def watch(self, kind, values):
        self.windows[len(self.rows)] = (kind,values)

    def end(self, duration):
        self.add(1,duration)
        self.add(5)
        self.command(1)
        self.add(4)

    def hazards(self):
        c = self.command
        h = self.host
        self.add(3)
        self.version = 1
        c(36,b'\x01',3)
        self.install([0])
        for half in (25,10,8):
            self.h=half
            start=len(self.rows)+1
            h.load(bytes(range(16)))
            h.play(16)
            self.cadence.append((start,half))
            self.add(4)
            self.state(2,16)
            h.clear()
        for n in range(1,17):
            data=bytes(range(n))
            h.load(data)
            self.state(2,n)
            c(38,bytes([1 if n!=1 else 2]),3)
            c(38,bytes([32+n]),4)
            h.play(n,cyclic=True)
            self.add(4)
            self.state(2,n)
        for n in (0,17,128,255):
            c(36,bytes([n]),4)
        for op in range(32,40):
            c(op,bytes(2),2)
        c(36,b'\x05')
        for cut in range(1,48):
            c(32,b'abcd',cut=cut)
        self.state(1,5,0)
        c(33,b'efgh',3)
        c(32,b'abcd',cut=48)
        c(32,b'wxyz',3)
        c(37,status=3)
        self.state(1,5,4)
        c(33,b'eXYZ')
        c(37,cut=16)
        c(37,status=3)
        self.state(2,5)
        for op,data in [(6,b''),(7,b'1'),(10,b'12'),(19,b'1234')]:
            c(op,data,3)
        h.stop()
        self.state(2,5)
        c(36,b'\x04')
        h.stop()
        self.state()
        h.load(b'abc')
        h.clear()
        self.state()
        c(7,b'a')
        c(36,b'\x03',3)
        h.clear()
        c(19,bytes.fromhex('01010800'))
        c(20,bytes.fromhex('04000000'))
        c(21,bytes(2))
        c(36,b'\x03',3)
        c(22)
        h.load(b'abc')
        c(2,b'\x01')
        self.state()
        c(36,b'\x03',3)
        self.install([0])
        h.load(b'abc')
        c(13,bytes.fromhex('000a0040'))
        self.state()
        for op,cyclic in [('GET_TX 0',False),('COUNT_RX',False),('BUF_READ_RX',True),
                          ('BUF_REWIND',True),('BUF_APPEND_RX',True),('BUF_APPEND_RX',False)]:
            self.install(compile_image(op+'\nHALT'))
            h.load(b'x')
            h.play(1,cyclic=cyclic)
            self.add(4,expected=0x95)
            self.state()
        self.install(compile_image('BUF_READ_RX\nBUF_READ_RX\nHALT'))
        h.load(b'x')
        h.play(1)
        self.add(4,expected=0x90)
        self.state()
        # Interrupt at each boundary before the last serialized lane.
        for tag in (6,7):
            for elapsed in range(3):
                self.install([0])
                c(36,b'\x04')
                self.add(tag,elapsed)
                self.version=1
                c(13,bytes.fromhex('000a0040'))
                self.state()
                c(37,status=3)
        for tag in (2,3):
            self.install(image('sent'))
            h.start_sent([0x123456])
            self.add(1,3000)
            self.add(tag)
            self.version=1
            self.add(4)
            c(12,reply=bytes([1,255]))
            c(13,bytes.fromhex('000a0040'))
            self.state()
            c(38,b'\x83',3)

    def build(self,enabled):
        c=self.command
        c(12,reply=bytes([1,self.flags]))
        if not enabled:
            for op in range(32,40):
                c(op,status=1)
        # Identical ordinary FOLD programs and host assistance on both arms.
        self.install(pixels(True))
        c(10,PIXELS[:4])
        c(6)
        self.watch('staged',PIXELS)
        for i in range(4,15,4):
            c(10,PIXELS[i:i+4])
        self.end(60000)
        self.install(image('sent'))
        c(10,SAMPLES[0].to_bytes(3,'big'))
        c(6)
        self.watch('sent',SAMPLES*2)
        t=2850
        for j,v in enumerate(SAMPLES*2):
            t+=sent_period(v)
            if j<9:
                self.add(1,t-3500)
                c(10,SAMPLES[(j+1)%5].to_bytes(3,'big'))
        self.end(t-300)
        if not enabled:
            return
        self.hazards()
        # No protocol-specific framing. Reuse one raw serializer for any N.
        self.install(compile_image('OE 1,1\nagain:\nGET_TX 1\n'+'TXBIT P0,MSB\n'*8+'JMP again'))
        for n in range(1,17):
            data=bytes((0x80+n+37*j)%256 for j in range(n))
            self.host.load(data)
            self.host.play(n,cyclic=True)
            self.watch('raw',data)
            self.end(600)
            self.state(2,n)
        h=self.host
        self.install(pixels(False))
        for i,data in enumerate([PIXELS,PIXELS,PIXELS[::-1]]):
            if i!=1:
                h.load(data)
            h.play(15)
            self.watch('direct',data)
            self.state(3,15)
            self.end(60000)
            self.state(2,15)
        self.install(image('sent'))
        for j,values in enumerate([SAMPLES,SAMPLES,SAMPLES[::-1]]+[SAMPLES[:i] for i in range(1,5)]):
            if j==1:
                h.play(15,cyclic=True)
            else:
                h.start_sent(values)
            self.watch('sent',values*2)
            if j==0:
                for op,data in [(36,b'\x02'),(32,b'abcd'),(37,b''),(38,b'\x8f'),
                                (9,b''),(7,b'x'),(2,b'\x01')]:
                    c(op,data,3)
                self.state(4,15)
            self.end(2550+sum(map(sent_period,values*2)))
            self.state(2,3*len(values))


def sent_period(v):
    digits=[(v>>i)&15 for i in range(20,-1,-4)]
    crc=5
    for a in digits+[0]:
        for i in range(3,-1,-1):
            crc=((crc<<1)|((a>>i)&1))^(0x1d if crc&8 else 0)
    return 8400+150*(8*12+sum(digits)+crc)+3600


def validate(kind,values,edges):
    if kind=='sent':
        assert len(edges)==len(values)*20
        t=2850
        for i,v in enumerate(values):
            frame=edges[20*i:20*i+20]
            assert frame[0]==(t,0) and [x[1] for x in frame]==[0,1]*10
            check('sent',{'edges':frame},[(v>>j)&15 for j in range(20,-1,-4)])
            t+=sent_period(v)
        return
    if kind=='raw':
        wanted=[(0,0)]
        for j in range(60):
            for bit in range(8):
                level=(values[j%len(values)]>>(7-bit))&1
                if level!=wanted[-1][1]:
                    wanted.append((2+j*10+bit,level))
        assert edges==wanted
        return
    assert len(edges)==481 and edges[0][1]==0
    first=edges[0][0]
    if kind=='direct':
        assert first==0
    wanted=[(first,0)]
    for repeat in range(2):
        for i in range(120):
            t=first+15005+repeat*22561+63*i
            wanted.extend([(t,1),(t+(46 if values[i//8]&(128>>(i%8)) else 16),0)])
    assert edges==wanted, (edges[:5],wanted[:5],edges[241],wanted[241])
