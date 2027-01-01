import json
import unittest
from model.engine import HostError
from tools.assembler import AssemblyError
from experiments.seven.study import ROOT, QueuedEngine, assemble, run
from experiments.seven.verify import assess
from experiments.seven.oracle import check


class SevenProtocols(unittest.TestCase):
    def test_profiles(self):
        saved=ROOT.parents[1]/'docs/legacy/results/SEVEN_RC1_RESULTS.json'
        self.assertEqual(assess(),json.loads(saved.read_text()))

    def test_boundaries(self):
        e=QueuedEngine()
        e.write_tx_burst([1,2,3,4])
        with self.assertRaises(HostError):
            e.write_tx(5)
        self.assertEqual(list(e.tx_fifo),[1,2,3,4])
        for src in ('DELAY 65536','LOOP 256','HALT\n'*65):
            with self.assertRaises(AssemblyError):
                assemble(src,isa=2)

    def test_host_integrity_is_required(self):
        for k,data in [('lin',[0x92,0x96,0x69,0x6c]),('nec',[0x34,0xcb,0x96,0x68])]:
            r=run(k,tx=data,fast=True)
            self.assertEqual(r['trap'],0)
            with self.assertRaises(AssertionError):
                check(k,r,data)
