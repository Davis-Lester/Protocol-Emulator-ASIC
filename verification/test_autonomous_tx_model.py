import itertools, unittest
from experiments.autonomous_tx.model import *
from experiments.variable_packet.byte_isa import ByteEngine
from experiments.serial_rx.autonomous import get_timed_rx
from tools.byte_ops import BYTE_NAMES,encode_byte
from tools.isa_v2 import branch_rx

class AutoTxTests(unittest.TestCase):
    def engine(self,words,cfg=None,depth=32):
        e=TxEngine(depth=depth);e.load_program(words);e.configure_tx(cfg or Config(bit_ticks=4));e.start();return e
    def test_encoding_reserved_and_old_decoder(self):
        valid=0
        for op in range(16):
            for arg in range(256):
                w=TAG|(op<<16)|(arg<<8)
                legal=op<4 and (op==2 or arg==0)
                if legal:
                    name,a=decode(w);self.assertEqual(encode(name,a),w);valid+=1
                else:
                    with self.assertRaises(ValueError):decode(w)
                old=ByteEngine();old.load_program([w,0]);old.start();old.tick(4)
                self.assertEqual(old.fault,Fault.ILLEGAL_INSTRUCTION)
        self.assertEqual(valid,259)
        for t in range(65536):self.assertNotEqual(get_timed_rx(t)&0xF000FF,TAG)
        for n in BYTE_NAMES:
            for a in range(64 if n in ('CALL','BR_COUNT_ZERO','BR_RX_GT_CAP','BR_BUF_END') else 1):
                self.assertNotEqual(encode_byte(n,a)&0xF000FF,TAG)
        for v in range(256):
            for target in range(64):self.assertNotEqual(branch_rx(target,v)&0xF000FF,TAG)
        self.assertEqual(TAG&1,0) # Every packed SERIAL has bit zero set.
    def test_config_pack_roundtrip_and_rejection(self):
        for pin,owner,width,parity,stop,msb,idle in itertools.product(range(8),['host','engine'],range(5,9),['none','even','odd'],[1,2],[False,True],[0,1]):
            c=Config(pin,owner,width,parity,stop,msb,idle,65535,65535,65535)
            self.assertEqual(Config.unpack(c.pack()),c)
        for k,v in [('pin',8),('width',4),('stop_bits',0),('bit_ticks',3),('gap',-1),('timeout',65536),('msb',1)]:
            with self.assertRaises(ValueError):Config(**{k:v})
        for data in [b'',bytes(10),bytes([1,128,8,0,4,0,0,0,0,0])]:
            with self.assertRaises(ValueError):Config.unpack(data)
    def test_independent_framing_all_modes(self):
        for width,parity,stop,msb,idle in itertools.product(range(5,9),['none','even','odd'],[1,2],[False,True],[0,1]):
            cfg=Config(width=width,parity=parity,stop_bits=stop,msb=msb,idle=idle,bit_ticks=4)
            value=0x96;e=self.engine([encode('TX_IMM',value),encode('TX_DRAIN'),0],cfg)
            rows=[]
            while e.running:rows.append(e.tick(4))
            first=next(i for i,r in enumerate(rows) if r.uio_oe&2 and (r.uio_out>>1)&1!=idle)
            # Construct from integer data/parity rather than the model's levels().
            bits=[(value>>k)&1 for k in (range(width-1,-1,-1) if msb else range(width))]
            logical=[0,*bits]
            if parity!='none':logical.append(((value&((1<<width)-1)).bit_count()&1)^(parity=='odd'))
            logical += [1]*stop
            for k,b in enumerate(logical):
                self.assertTrue(all(r.uio_oe&2 and ((r.uio_out>>1)&1)==(b^(1-idle)) for r in rows[first+k*4:first+(k+1)*4]))
                self.assertEqual(len(rows[first+k*4:first+(k+1)*4]),4)
            self.assertEqual(rows[-1].uio_oe,0)
    def test_queue_snapshot_backpressure_drain_gap(self):
        e=self.engine([encode('TX_PUT'),encode('TX_RX'),encode('TX_IMM',0xA5),encode('TX_DRAIN'),0],Config(bit_ticks=4,gap=3),depth=1)
        e.tx_shift=0x96;e.rx_shift=0x53
        e.tick(4);self.assertEqual(list(e.tx_queue),[0x96])
        e.tx_shift=0;e.tick(4);self.assertEqual(list(e.tx_queue),[0x53]);self.assertEqual(e.tx_frames,[(2,0x96)])
        e.rx_shift=0
        for _ in range(39):r=e.tick(4)
        self.assertEqual(e.pc,2)
        e.tick(4);self.assertEqual(e.pc,2) # gap still occupies consumer
        while e.running:e.tick(4)
        self.assertEqual([v for _,v in e.tx_frames],[0x96,0x53,0xA5])
        self.assertEqual([s for s,_ in e.tx_frames],[2,45,88])
        self.assertFalse(e.tx_queue);self.assertIsNone(e.active_tx)
    def test_timeout_and_atomic_host_ownership(self):
        e=self.engine([encode('TX_IMM',1),encode('TX_IMM',2),encode('TX_IMM',3),0],Config(bit_ticks=100,timeout=2),depth=1)
        for _ in range(4):e.tick(4)
        self.assertEqual(e.fault,Fault.TX_TIMEOUT);self.assertEqual(e.uio_oe,0);self.assertFalse(e.tx_queue)
        e=self.engine([0x3000FF,0],Config(owner='host'),depth=4)
        e.write_tx_burst([1,2,3]);before=list(e.tx_queue)
        with self.assertRaises(HostError):e.write_tx_burst([4,5])
        self.assertEqual(list(e.tx_queue),before)
        e=self.engine([encode('TX_PUT'),0],Config(owner='host'));e.tick(4)
        self.assertEqual(e.fault,Fault.ILLEGAL_INSTRUCTION)
        e=self.engine([0x3000FF,0]);
        with self.assertRaises(HostError):e.write_tx(1)
        with self.assertRaises(HostError):e.configure_tx(None)
    def test_lifecycle_priority_and_config_retention(self):
        for action in ['stop','reset','deselect','halt','fault','clear']:
            e=self.engine([encode('TX_IMM',0x96),0x3000FF,0]);e.tick(4);e.tick(4)
            self.assertIsNotNone(e.active_tx)
            if action=='stop':r=e.tick(4,stop=True,tx_write=9)
            elif action=='reset':r=e.tick(4,reset=True,tx_write=9)
            elif action=='deselect':r=e.tick(4,ena=False,tx_write=9)
            elif action in ['halt','fault']:
                e.memory[e.pc]=0 if action=='halt' else 0xF00001;r=e.tick(4)
            else:e.stop();e.clear();r=e.tick(4)
            self.assertEqual(e.uio_oe,0);self.assertFalse(e.tx_queue);self.assertIsNone(e.active_tx)
            if action in ['reset','deselect']:self.assertIsNone(e.tx_config);self.assertFalse(e.program_valid)
            else:self.assertIsNotNone(e.tx_config)
            if action=='deselect':
                with self.assertRaises(HostError):e.start()
            if action=='stop':
                e.start();e.tick(4);self.assertEqual(len(e.tx_queue),1);self.assertEqual(e.tx_frames,[])
    def test_pin_ownership_and_disabled_preflight(self):
        for word in [0x100202,0x200202,0x900001,0x800000,SerialWord(1,8,tx=0,from_latch=True).encode(),SerialWord(0,8,tx=1,from_latch=True).encode()]:
            e=self.engine([word,0]);e.tick(4);self.assertEqual(e.fault,Fault.ILLEGAL_INSTRUCTION);self.assertEqual(e.uio_oe,0)
        e=TxEngine(enabled=False);e.load_program([0]);prior=(e.program_valid,e.memory.copy())
        with self.assertRaises(HostError):e.load_program([encode('TX_PUT'),0])
        self.assertEqual((e.program_valid,e.memory),prior)
        e=TxEngine();e.configure_receiver(engine_owner=True)
        with self.assertRaises(HostError):e.configure_tx(Config(pin=2))
        e=TxEngine();e.configure_tx(Config(pin=2))
        with self.assertRaises(HostError):e.configure_receiver(engine_owner=True)
        e=TxEngine();e.configure_od(2)
        with self.assertRaises(HostError):e.configure_tx(Config())
    def test_all_abort_phases_and_same_edge_full_replacement(self):
        for when in [1,2,7,18,37,41,42]:
            for signal in ['stop','reset','ena']:
                e=self.engine([encode('TX_IMM',0x96),0x30FFFF,0])
                for _ in range(when):e.tick(4)
                e.tick(4,**{signal:False if signal=='ena' else True})
                self.assertFalse(e.running);self.assertEqual(e.uio_oe,0)
                self.assertEqual(e.uio_out,0);self.assertFalse(e.tx_queue);self.assertIsNone(e.active_tx)
        e=self.engine([encode('TX_IMM',1),encode('TX_IMM',2),encode('TX_IMM',3),encode('TX_DRAIN'),0],depth=1)
        e.tick(4);e.tick(4)
        for _ in range(39):e.tick(4)
        self.assertEqual(e.pc,2);self.assertEqual(list(e.tx_queue),[2])
        r=e.tick(4);self.assertTrue(r.retired);self.assertEqual(e.pc,3)
        self.assertEqual(list(e.tx_queue),[3]);self.assertEqual(e.tx_frames[-1],(42,2))
    def test_host_stream_status_and_drain_timeout(self):
        e=self.engine([0x500000],Config(owner='host',bit_ticks=4),depth=4)
        e.write_tx_burst([0x12,0x34])
        for _ in range(81):e.tick(4)
        self.assertEqual([v for _,v in e.tx_frames],[0x12,0x34]);self.assertFalse(e.tx_queue);self.assertIsNone(e.active_tx)
        e=self.engine([encode('TX_IMM',1),encode('TX_DRAIN'),0],Config(bit_ticks=100,timeout=1))
        e.tick(4);e.tick(4);self.assertEqual(e.fault,Fault.TX_TIMEOUT);self.assertEqual(e.uio_oe,0)
    def test_disabled_config_legacy_trace(self):
        words=assemble('OUT 2,2\nOE 2,2\nLOAD_TX 150\nLOOP 8\nTXBIT 1,0\nDELAY 4\nDJNZ 4\nHALT',isa=2)
        a=ByteEngine();b=TxEngine()
        for e in [a,b]:e.load_program(words);e.start()
        for _ in range(80):self.assertEqual(a.tick(4),b.tick(4))
if __name__=='__main__':unittest.main()
