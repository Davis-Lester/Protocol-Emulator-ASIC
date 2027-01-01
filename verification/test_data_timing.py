"""Exercise private encodings without exporting an RC1 opcode."""
import json
import unittest

from experiments.autonomous_tx.model import Config
from experiments.full_duplex_isa.model import Profile, QueuedEngine
from experiments.data_timing.extension import Proposed, encode, compile_image
from experiments.data_timing.study import CASES, ROOT, compare, run
from model.engine import Fault


def machine(source,engine=None):
    e=engine or Proposed()
    e.load_program(compile_image(source+'\nHALT'))
    e.start()
    return e


class BitTiming(unittest.TestCase):
    def test_profiles(self):
        saved=json.loads((ROOT.parents[1]/'docs/legacy/results/DATA_TIMING_RESULTS.json').read_text())
        for k,values in CASES.items():
            self.assertEqual(compare(k,values),saved['profiles'][k])

    def test_exhaustive_shift(self):
        for direction in ['MSB','LSB']:
            for action in ['SHIFT','FOLD']:
                e=machine(f'BITTIME {direction},{action},3')
                for value in range(256):
                    e.stop()
                    e.start()
                    e.tx_shift=value
                    e.rx_shift=0x8a
                    msb=direction=='MSB'
                    bit=(value>>(7 if msb else 0))&1
                    for t in range(1+bit*3):
                        row=e.tick()
                        self.assertEqual(row.retired,t==bit*3)
                        self.assertEqual(e.tx_shift,(value*2)%256 if msb else value//2)
                        self.assertEqual(e.rx_shift,20+bit if action=='FOLD' else 0x8a)
                        self.assertEqual(row.uio_oe,0)

    def test_drive(self):
        for direction in ['MSB','LSB']:
            for action in ['KEEP','DRIVE']:
                for polarity in ['POS','NEG']:
                    for pin in range(8):
                        e=machine(f'BITTIME {direction},{action},P{pin},{polarity},4')
                        e.tx_shift=0x80
                        for t in range(4):
                            self.assertEqual(e.tick().retired,t==3)
                            self.assertEqual(e.out,int((direction=='MSB')!=(polarity=='NEG'))<<pin)
                            self.assertEqual(e.tx_shift,128 if action=='KEEP' else 0 if direction=='MSB' else 64)

    def test_limits_and_rejection(self):
        for text in ['BITTIME MSB,FOLD,65536','BITTIME MSB,KEEP,P0,NEG,0',
                     'BITTIME LSB,DRIVE,P8,POS,1','BITTIME MSB,KEEP,P0,NEG,8193']:
            with self.assertRaises(ValueError):
                encode(text)
        for text,clocks in [('BITTIME LSB,FOLD,65535',65536),('BITTIME MSB,KEEP,P0,NEG,8192',8192)]:
            e=machine(text)
            e.tx_shift=255
            for i in range(clocks):
                self.assertEqual(e.tick().retired,i==clocks-1)
            self.assertEqual(machine(text,QueuedEngine()).tick().fault,Fault.ILLEGAL_INSTRUCTION)

    def test_abort_and_ownership(self):
        for event in [dict(stop=True),dict(reset=True),dict(ena=False)]:
            e=machine('OE 1,1\nBITTIME MSB,DRIVE,P0,POS,100')
            e.tick()
            self.assertFalse(e.tick().retired)
            r=e.tick(**event)
            self.assertFalse(r.running)
            self.assertEqual(r.uio_oe,0)
            self.assertIsNone(e._remaining)
        for pin in (1,3,4,5,6):
            e=Proposed()
            e.configure(Profile())
            e.configure_tx(Config())
            machine(f'BITTIME MSB,DRIVE,P{pin},POS,1',e)
            self.assertEqual(e.tick().fault,Fault.ILLEGAL_INSTRUCTION)

    def test_readback_controls(self):
        for k in ['dali','nec','sent','compact']:
            with self.assertRaises(AssertionError):
                run(k,'rc1',CASES[k][:1] if k=='sent' else CASES[k],feedback=False)
