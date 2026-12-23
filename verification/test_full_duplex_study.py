"""Independent bounds, adversarial event ordering and current host framing."""
import unittest
from experiments.full_duplex.study import Events, schedule, host_cost, calibrate, relay
from tools.spi_host import command

class DuplexStudyTests(unittest.TestCase):
    def test_serial_calibration(self):
        self.assertEqual(len(calibrate()),12)
    def test_no_work_wire_bound(self):
        r=schedule(period=160,cost=0,depth=1,count=10)
        self.assertEqual(r['cycles'],1604)
        self.assertEqual(r['max_completion_latency_cycles'],4)
    def test_saturated_cpu_bound(self):
        r=schedule(period=20,cost=96,depth=2,count=10)
        self.assertEqual(r['cycles'],20+10*100)
        self.assertEqual(r['lost'],0)
    def test_blackout_boundary(self):
        self.assertEqual(schedule(period=1740,cost=64,depth=5,blackout=10000,protocol='uart')['lost'],0)
        self.assertEqual(schedule(period=1740,cost=64,depth=4,blackout=10000,protocol='uart')['lost'],1)
    def test_finite_fifo_does_not_cure_overload(self):
        a=schedule(period=10,cost=16,depth=32,count=32,protocol='uart')
        b=schedule(period=10,cost=16,depth=32,count=1000,protocol='uart')
        self.assertEqual(a['lost'],0)
        self.assertGreater(b['lost'],0)
    def test_spi_stretches_without_loss(self):
        r=schedule(period=10,cost=16,depth=1,count=1000)
        self.assertEqual(r['lost'],0);self.assertGreater(r['paused_cycles'],0)
    def test_ack_and_arrival_set_wins(self):
        e=Events();self.assertEqual(e.step(ack=8,raised=8,busy=True),8)
        self.assertEqual(e.step(ack=8,busy=True),0)
    def test_level_readiness_survives_ack(self):
        e=Events();self.assertEqual(e.step(ack=7,rx_count=3,tx_free=1,busy=False),7)
        self.assertEqual(e.step(rx_count=2,busy=True),1)
        self.assertEqual(e.step(busy=True),0)
    def test_reset_clears_error(self):
        e=Events();e.step(raised=8);e.reset();self.assertEqual(e.errors,0)
    def test_host_framing(self):
        lengths=[]
        def exchange(frame):
            lengths.append(len(frame));out=bytearray(len(frame));n=frame[2] if frame[0]==11 else 0
            out[3+frame[1]]=n
            return bytes(out)
        for _ in range(64):
            command(exchange,7,bytes(4));command(exchange,11,bytes([4]),read=4)
        self.assertEqual(sum(lengths),host_cost()['spi_wire_bytes'])
    def test_polling_is_not_free(self):
        kw=dict(period=160,cost=64,depth=4)
        self.assertGreater(schedule(**kw,policy='poll')['dispatch_or_poll_cycles'],schedule(**kw)['dispatch_or_poll_cycles'])
    def test_uart_output_skew(self):
        self.assertEqual(relay(count=100)['lost'],0)
        self.assertGreater(relay(count=256,outgoing=1810,rx_depth=2,tx_depth=4)['lost'],0)
    def test_uart_no_reorder_on_backpressure(self):
        r=relay(count=100,outgoing=2000,rx_depth=2,tx_depth=4)
        self.assertEqual(r['replied']+r['lost'],100)
        self.assertGreater(r['enqueue_stall_cycles'],0)
    def test_invalid_configuration(self):
        with self.assertRaises(ValueError):schedule(period=0,cost=0,depth=1)

if __name__=='__main__':unittest.main()
