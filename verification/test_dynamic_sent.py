import json
import unittest

from model.engine import Fault, HostError
from experiments.dynamic_sent.study import ROOT, encode, run, validate
from experiments.dynamic_sent.verify import report, stream


class DynamicSent(unittest.TestCase):
    def test_measured_trains(self):
        saved=ROOT.parents[1]/'docs/legacy/results/DYNAMIC_SENT_RESULTS.json'
        self.assertEqual(report(False),json.loads(saved.read_text()))

    def test_service_window(self):
        # First byte consumed at 2846. FF's first two nibbles maximize
        # second-byte wait. Eager refill cannot fit before that read.
        first=b'\xff'*3
        second=bytes(3)
        with self.assertRaises(HostError):
            run('full',first,{21096:second},fast=True)
        for t in (21098,44245):
            r=run('full',first,{t:second},fast=True)
            self.assertEqual(validate(r,[0xffffff,0]),[41400,27150])
        late=run('full',first,{44346:second},fast=True)
        self.assertEqual(late['edges'][20][0],2850+41400+100)
        with self.assertRaises(AssertionError):
            validate(late,[0xffffff,0])

    def test_partial_update(self):
        for mode,n in [('compact',1),('full',1),('full',2)]:
            result=run(mode,bytes(n),fast=True)
            self.assertEqual(result['fault'],Fault.TX_TIMEOUT)
            self.assertLess(len(result['edges']),20)

    def test_negative_controls(self):
        pair=[0x123,0xabc]
        compact=stream('compact',pair,True)
        full=stream('full',pair,True)
        self.assertEqual(compact['edges'],full['edges'])
        with self.assertRaises(AssertionError):
            validate(full,pair[::-1])
        t,b=full['edges'][6]
        full['edges'][6]=(t+1,b)
        with self.assertRaises(AssertionError):
            validate(full,pair)
        bad=bytearray(encode('compact',pair[0]))
        bad[-1]^=1
        with self.assertRaises(AssertionError):
            validate(run('compact',bad,fast=True),pair[:1])
        with self.assertRaises(AssertionError):
            validate(run('full',bytes(3),fast=True,feedback=False),[0])
