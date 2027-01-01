"""Fast software checks only. HDL simulation runs separately."""
import unittest
from experiments.transactions.demo import packed, demo
from experiments.transactions.link import Link, Sender, request, expected_ack, transact
from experiments.transactions.swap import workload


class TransactionTests(unittest.TestCase):
    def test_loader_images(self):
        _,rows=workload()
        # Rebuild each image from BEGIN_LOAD and WRITE_WORD traffic to catch
        # swapped byte order or a missing reload in the host stimulus.
        images=[]
        for row in rows:
            tag,_,count,_,data,_=row.split()
            if tag!='0':
                continue
            wire=int(data,16).to_bytes(int(count)//8,'big')
            if wire[0]==2:
                images.append(bytearray())
            if wire[0]==3:
                self.assertEqual(wire[1],3)
                images[-1].extend(wire[2:5])
        self.assertEqual(images,[packed(n) for n in (56,64,56)])

    def test_same_input_changes_policy(self):
        results=demo()
        self.assertEqual([len(x['spi'])//2 for x in results],[0,16,16,0,16,0,0,16,16])
        self.assertEqual(results[4]['response'],'51faa6')
        self.assertEqual(results[5],dict(results[4],event='retry',spi=''))

    def test_lost_ack_does_not_repeat_transfer(self):
        engine,sender=Link(),Sender()
        for seq,payload in [(1,b'\x00'),(2,bytes(range(16))),(1,b'\xff')]:
            ok,rows=transact(engine,sender,payload,('ack_loss','bad_ack'))
            self.assertTrue(ok)
            self.assertEqual([r['spi'] for r in rows],[payload,b'',b''])
            self.assertEqual([r['ack'] for r in rows],[expected_ack(seq,payload)]*3)
            self.assertLess(rows[0]['last_spi'],rows[0]['first'])

    def test_exhausted_sender_keeps_pending_request(self):
        sender=Sender()
        ok,rows=transact(Link(),sender,b'X',('ack_loss',)*3)
        self.assertFalse(ok)
        self.assertEqual(sender.transmit(),request(1,b'X'))
        self.assertEqual(b''.join(r['spi'] for r in rows),b'X')
        with self.assertRaises(ValueError):
            sender.begin(b'Y')

    def test_restart_loses_history(self):
        link=Link()
        raw=request(1,b'A')
        self.assertEqual(link.attempt(raw)['spi'],b'A')
        self.assertEqual(link.attempt(raw)['spi'],b'')
        link.engine.stop()
        link.boot()
        self.assertEqual(link.attempt(raw)['spi'],b'A')
