import unittest, random
from dataclasses import replace
from experiments.full_duplex_isa.model import *
from experiments.full_duplex_isa.verify import spi_episode,SPI_BRIDGE,UART_RELAY,Peer,crc_spi_episode,COUNTED
from experiments.autonomous_tx.model import Config

class QueuedISATests(unittest.TestCase):
    def engine(self,source,profile=Profile()):
        e=QueuedEngine();e.configure(profile);e.load_program(compile_source(source));e.start();return e
    def test_roundtrip(self):
        for name in NAMES:
            for a in range(256):
                try:w=encode(name,a)
                except ValueError:continue
                self.assertEqual(encode(*decode(w)),w)
        for m in range(1,64):
            for target in range(64):self.assertEqual(encode(*decode(encode('BR_EVENT',m,target))),encode('BR_EVENT',m,target))
        for src in [SPI_BRIDGE,UART_RELAY,'XFER_COUNT 1\nHALT']:
            words=compile_source(src);self.assertEqual(compile_source(listing(words)),words)
    def test_reserved(self):
        for op in range(16):
            for a in range(256):
                w=TAG|op<<16|a<<8
                try:n,v,t=decode(w)
                except ValueError:continue
                self.assertLess(op,9);self.assertEqual(encode(n,v,t),w)
        with self.assertRaises(ValueError):encode('EVENT_WAIT',0)
        with self.assertRaises(ValueError):encode('BR_EVENT',1,64)
        with self.assertRaises(ValueError):decode(TAG|15<<16)
    def test_spi_modes_and_timing(self):
        for mode in range(4):
            for msb in [False,True]:
                for h in [3,10]:spi_episode(mode,msb,h)
    def test_nonblocking_snapshot(self):
        e=self.engine('LOAD_TX 165\nXFER_PUT\nLOAD_TX 90\nDELAY 200\nJMP 4')
        for _ in range(5):e.tick()
        self.assertEqual(e.tx_shift,90);self.assertIsNotNone(e.worker)
        self.assertEqual(e.worker._transfer.tx_byte,165)
    def test_rx_reservation_and_backpressure(self):
        e=self.engine('XFER_IMM 1\nJMP 0')
        for _ in range(3000):e.tick(32)
        self.assertEqual(len(e.completed),8);self.assertIsNone(e.worker)
        self.assertEqual(len(e.pending),8);self.assertEqual(e.events()&TX_SPACE,0)
        e.completed.popleft();e.tick(32);self.assertIsNotNone(e.worker)
        self.assertLessEqual(len(e.completed)+int(e.worker is not None),8)
    def test_soft_timeouts(self):
        for source,reason in [('XFER_POP','pop'),('EVENT_WAIT 1','event')]:
            e=self.engine('EVENT_TIMEOUT 3\n'+source+'\nJMP 2')
            for _ in range(4):e.tick()
            self.assertEqual(e.pc,2);self.assertEqual(e.last_timeout,reason)
            self.assertTrue(e.events()&TIMEOUT);self.assertFalse(e.fault)
        e=self.engine('EVENT_TIMEOUT 1\nXFER_IMM 1\nXFER_DRAIN\nJMP 3');e.tick();e.tick();e.tick()
        self.assertEqual(e.last_timeout,'drain')
    def test_full_admission_timeout_atomic(self):
        e=self.engine('EVENT_TIMEOUT 2\nXFER_IMM 1\nJMP 1');e.completed.extend(range(8));e.pending.extend(range(8))
        e.tick();e.tick();e.tick();self.assertEqual(e.last_timeout,'admission');self.assertEqual(list(e.pending),list(range(8)))
    def test_ready_wins_deadline(self):
        e=self.engine('EVENT_TIMEOUT 1\nXFER_POP\nJMP 2');e.tick();e.completed.append(90);e.tick()
        self.assertEqual(e.rx_shift,90);self.assertFalse(e.sticky)
    def test_completion_on_timeout_boundary(self):
        for limit,timeout in [(159,True),(160,False)]:
            e=self.engine(f'XFER_IMM 1\nEVENT_TIMEOUT {limit}\nXFER_POP\nJMP 3')
            for _ in range(162):e.tick(32)
            self.assertEqual(bool(e.sticky&TIMEOUT),timeout)
            if not timeout:self.assertEqual(e.rx_shift,255)
    def test_count_snapshots(self):
        e=self.engine('XFER_COUNT 0\nXFER_COUNT 1\nXFER_COUNT 2\nXFER_COUNT 3\nJMP 4')
        e.pending.extend([1,2]);e.completed.extend(range(8));values=[]
        for _ in range(4):e.tick();values.append(e.rx_shift)
        self.assertEqual(values,[2,8,6,0])
    def test_ack_set_dominates_and_level(self):
        e=self.engine('EVENT_ACK 24\nEVENT_WAIT 1\nJMP 2');e.completed.append(9);e.tick(raised=TIMEOUT|ERROR)
        self.assertEqual(e.sticky,24);e.tick();self.assertEqual(e.pc,2)
    def test_owner_and_atomic_host_burst(self):
        e=self.engine('JMP 0',Profile(owner='host'));e.host_put([1]*4);e.host_put([2]*4)
        with self.assertRaises(HostError):e.host_put([3,4])
        self.assertEqual(len(e.pending),8)
        with self.assertRaises(HostError):e.host_pop(1)
        e.memory[0]=encode('XFER_POP');e.tick();self.assertEqual(e.fault,Fault.ILLEGAL_INSTRUCTION)
        e=self.engine('JMP 0')
        with self.assertRaises(HostError):e.host_put([1])
    def test_pin_config_atomic(self):
        e=QueuedEngine();e.configure_tx(Config(pin=1));e.configure(Profile())
        with self.assertRaises(HostError):e.configure(Profile(tx=1))
        self.assertEqual(e.profile,Profile())
        e.configure_receiver(engine_owner=True)
        with self.assertRaises(HostError):e.configure(replace(e.profile,rx=2))
        e.load_program([0x100808]);e.start();e.tick();self.assertEqual(e.fault,Fault.ILLEGAL_INSTRUCTION)
    def test_lifecycle_at_every_phase(self):
        for phase in range(1,180):
            for action in ['stop','reset','deselect']:
                e=self.engine('XFER_IMM 1\nEVENT_WAIT 1\nJMP 2')
                for _ in range(phase):e.tick(32)
                e.tick(32,**({'stop':True} if action=='stop' else {'reset':True} if action=='reset' else {'ena':False}))
                self.assertEqual(e.counts(),(0,0,8,0));self.assertEqual(e.events(),0);self.assertEqual(e.uio_oe,0)
                for _ in range(200):e.tick(32)
                self.assertEqual(len(e.completed),0)
                if action=='stop':e.start();self.assertFalse(e.sticky)
                else:self.assertFalse(e.program_valid)
    def test_fault_cancels(self):
        e=self.engine('XFER_IMM 1\nTRAP 7');e.tick();e.tick();self.assertFalse(e.running);self.assertEqual(e.counts(),(0,0,8,0))
    def test_target_checked_even_untaken(self):
        e=self.engine('BR_EVENT 1, 63');e.tick();self.assertEqual(e.fault,Fault.PC_RANGE)
    def test_profile_record(self):
        for mode in range(4):
            for msb in [False,True]:
                for owner in ['host','engine']:
                    p=Profile(mode=mode,msb=msb,owner=owner);self.assertEqual(Profile.unpack(p.pack()),p)
        with self.assertRaises(ValueError):Profile.unpack(bytes(10))
    def test_random_host_contention(self):
        rng=random.Random(7231);values=[rng.randrange(256) for _ in range(200)];responses=[rng.randrange(256) for _ in range(200)]
        p=Profile(owner='host');e=self.engine('JMP 0',p);peer=Peer(p,responses);sent=0;got=[]
        for _ in range(100000):
            if sent<len(values) and rng.randrange(3)==0:
                n=min(4,8-len(e.pending),len(values)-sent)
                if n:e.host_put(values[sent:sent+n]);sent+=n
            if e.completed and rng.randrange(4)==0:got.extend(e.host_pop(min(rng.randrange(1,5),len(e.completed))))
            row=e.tick(peer.level<<p.rx);peer.observe(row)
            self.assertLessEqual(len(e.completed)+int(e.worker is not None),8)
            if len(got)==len(values):break
        self.assertEqual(peer.received,values);self.assertEqual(got,responses)
        with self.assertRaises(HostError):e.configure(Profile())
    def test_counted_program(self):
        e=self.engine(COUNTED);p=e.profile;peer=Peer(p,[0x96]);got=[]
        for _ in range(5000):
            row=e.tick(peer.level<<p.rx);peer.observe(row)
            if row.retired and row.word==encode('XFER_POP'):got.append(e.rx_shift)
            if not e.running:break
        self.assertEqual(got,[0x96]*8);self.assertFalse(e.fault)
    def test_crc_concurrent(self):
        result=crc_spi_episode();self.assertEqual(result['words'],53);self.assertEqual(result['uart_reply_bytes'],78)
    def test_disabled_event_reset_and_clear(self):
        e=self.engine('EVENT_WAIT 1');e.tick();self.assertEqual(e.wait_age,1)
        e.tick(stop=True);e.clear();e.start();self.assertEqual(e.wait_age,0)
        self.assertEqual(e.events(),TX_SPACE|IDLE)
    def test_uart_error_event_and_relay(self):
        from experiments.full_duplex_isa.verify import UARTPeer
        e=self.engine(UART_RELAY,None)
        # Configuration is stopped-only, even for independent UART resources.
        e.stop();e.configure_receiver(engine_owner=True);e.configure_tx(Config());e.start();peer=UARTPeer(174)
        wire=[1]*20
        for value,stop in [(0x96,1),(0xa5,0)]:
            for bit in [0,*((value>>i)&1 for i in range(8)),stop]:wire.extend([bit]*174)
            wire.extend([1]*2500)
        for bit in wire:
            row=e.tick(bit<<2);peer.observe(e.cycle,(row.uio_out>>1)&1 if row.uio_oe&2 else 1)
        self.assertEqual(peer.bytes,[0x96]);self.assertEqual(e.trap_code,2);self.assertEqual(e.uio_oe,0)
    def test_cancel_both_units(self):
        for action in ['stop','reset','deselect']:
            e=QueuedEngine();e.configure(Profile());e.configure_tx(Config())
            e.load_program(compile_source('XFER_IMM 1\nTX_IMM 42\nEVENT_WAIT 1\nJMP 3'));e.start()
            for _ in range(5):e.tick()
            self.assertIsNotNone(e.worker);self.assertIsNotNone(e.active_tx)
            e.tick(**({'stop':True} if action=='stop' else {'reset':True} if action=='reset' else {'ena':False}))
            self.assertIsNone(e.worker);self.assertIsNone(e.active_tx);self.assertEqual(len(e.tx_queue),0);self.assertEqual(e.uio_oe,0)
    def test_independent_negative_control(self):
        with self.assertRaisesRegex(AssertionError,'SPI/UART oracle'):spi_episode(mutate_receive=True)
    def test_production_rejects_new_tag(self):
        for w in [encode('XFER_IMM',255),encode('EVENT_WAIT',1),encode('BR_EVENT',1,0)]:
            e=TxEngine();e.load_program([w]);e.start();e.tick();self.assertTrue(e.fault)

if __name__=='__main__':unittest.main()
