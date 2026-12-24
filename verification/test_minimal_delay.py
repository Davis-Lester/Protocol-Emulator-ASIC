"""Minimal transmit-delay proposal. Frozen RC1 must still reject it."""
import unittest
from experiments.minimal_delay.model import Minimal, TAG, compile_image, ROOT, QueuedEngine
from experiments.minimal_delay.verify import candidate, compare, CASES
from model.engine import Fault


def start(engine, delay):
    engine.load_program(compile_image(f'FOLD {delay}\nHALT'))
    engine.start()
    return engine


class MinimalDelay(unittest.TestCase):
    def test_images(self):
        for k, words in [('sent', 59), ('nec', 29)]:
            result, _ = compare(k, CASES[k])
            self.assertEqual(result['words'], words)

    def test_controls(self):
        source = (ROOT/'sent.asm').read_text()
        for mutation in (source.replace('XOR_RX_IMM 29','XOR_RX_IMM 28'),
                         source.replace('FOLD 150','FOLD 151')):
            with self.assertRaises(AssertionError):
                candidate('sent', [0x123456], words=compile_image(mutation))
        with self.assertRaises(AssertionError):
            candidate('nec', CASES['nec'], swap=False)

    def test_fold(self):
        e = start(Minimal(), 3)
        for tx in range(256):
            e.stop()
            e.start()
            e.tx_shift, e.rx_shift = tx, 0x8a
            bit = tx >> 7
            for t in range(1 + 3*bit):
                r = e.tick()
                self.assertEqual(r.retired, t == 3*bit)
                self.assertEqual((e.tx_shift, e.rx_shift, r.uio_oe),
                                 ((tx << 1) & 255, 20 + bit, 0))

    def test_boundaries(self):
        for bad in [-1, 65536]:
            with self.assertRaises(ValueError):
                compile_image(f'FOLD {bad}')
        self.assertEqual(compile_image('FOLD 0'), [TAG])
        self.assertEqual(start(QueuedEngine(), 1).tick().fault, Fault.ILLEGAL_INSTRUCTION)
        for mode in (1, 2, 3, 8, 15):
            e = Minimal()
            e.load_program([0x900000 | mode << 16])
            e.start()
            self.assertEqual(e.tick().fault, Fault.ILLEGAL_INSTRUCTION)
        e = start(Minimal(), 65535)
        e.tx_shift = 128
        for i in range(65536):
            self.assertEqual(e.tick().retired, i == 65535)

    def test_cancel(self):
        for event in [dict(reset=True), dict(stop=True), dict(ena=False)]:
            e = start(Minimal(), 100)
            e.tx_shift = 128
            self.assertFalse(e.tick().retired)
            self.assertFalse(e.tick(**event).running)
            self.assertIsNone(e._remaining)
