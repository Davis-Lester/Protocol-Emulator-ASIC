"""Boundary tests for study-only queue and UART receive models."""
import unittest
from experiments.duplex.study import SizedReceiver, QueuedTX, Decoder, CHAR, trial

class DuplexStudyTests(unittest.TestCase):
    def test_simultaneous_rx_pop_push_and_overflow(self):
        r=SizedReceiver(2);r.fifo.extend([0x12,0x34]);r.state='stop';r.due=1;r.word=0x56
        self.assertEqual(r.step(1,1,pop=True),0x12)
        self.assertEqual(list(r.fifo),[0x34,0x56]);self.assertFalse(r.overrun)
        r.state='stop';r.due=2;r.word=0x78;r.step(2,1)
        self.assertTrue(r.overrun);self.assertEqual(list(r.fifo),[0x34,0x56])
        r.step(3,1,reset=True);self.assertFalse(r.overrun);self.assertFalse(r.fifo)
    def test_deeper_rx_and_bad_stop(self):
        r=SizedReceiver(4);r.fifo.extend([1,2]);r.state='stop';r.due=1;r.word=3;r.step(1,1)
        self.assertEqual(list(r.fifo),[1,2,3]);self.assertFalse(r.overrun)
        r.state='stop';r.due=2;r.step(2,0);self.assertTrue(r.framing_error)
        self.assertEqual(list(r.fifo),[1,2,3])
    def test_byte_snapshot_fifo_and_independent_decode(self):
        t=QueuedTX(1);d=Decoder();self.assertTrue(t.offer(0x96));self.assertFalse(t.offer(0x53))
        for cycle in range(1,2*CHAR+1):
            pin=t.step(cycle);d.step(cycle,pin)
            if cycle==1:self.assertTrue(t.offer(0x53))
        self.assertEqual(d.bytes,[0x96,0x53]);self.assertEqual([v for _,v in t.frames],[0x96,0x53])
    def test_cycle_baseline_under_receive_pressure(self):
        a=trial([16]*3,stock=True);b=trial([16]*3)
        self.assertEqual(a,b);self.assertGreater(a['lost'],0)
    def test_configuration_bounds(self):
        for depth in [0,-1]:
            with self.assertRaises(ValueError):SizedReceiver(depth)
            with self.assertRaises(ValueError):QueuedTX(depth)
if __name__=='__main__':unittest.main()
