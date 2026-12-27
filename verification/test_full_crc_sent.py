"""Default software regression for the full CRC-16 SENT image."""
import unittest
from binascii import crc_hqx
from hashlib import sha256

from experiments.full_crc.study import capture, code, image, play, sent_period, validate, wire


class FullCrcSent(unittest.TestCase):
    def test_image_and_encoder(self):
        self.assertEqual(len(code), 64)
        self.assertEqual(sha256(b''.join(w.to_bytes(3, 'big') for w in code)).hexdigest(),
                         '277e2cde583fbfd672d7591174e99f946bd5dfc437ac0d5fc8d2d24a62569922')
        self.assertEqual(wire([0x123456, 0xabcdef]).hex(), '123456b9abcdef85')
        for invalid in ([], [1]*5, [True], [-1], [1<<24]):
            with self.assertRaises(ValueError):
                wire(invalid)

    def test_both_rejections(self):
        for mask, fault, trap, cycles in [(1<<63, 7, 0x93, 109), (0x89, 2, 0, 108)]:
            data = (0x123456b9abcdef85 ^ mask).to_bytes(8, 'big')
            self.assertNotEqual(crc_hqx(data, 0), 0)
            e = play(code, data)
            self.assertEqual(capture(e, 300, False), (None, []))
            self.assertEqual((e.running, int(e.fault), e.trap_code, e.cycle),
                             (False, fault, trap, cycles))

    def test_cyclic_timing_and_crc4(self):
        for n in range(1, 5):
            values = [0x123456, 0xabcdef, 0xffffff, 0][:n]
            data = wire(values)
            self.assertEqual(crc_hqx(data, 0), 0)
            delay = 13*len(data)
            span = 2550 + sum(map(sent_period, values*2))
            oe, edges = capture(play(code, data), span+delay)
            self.assertEqual(oe, delay+4)
            shifted = [(t-delay, b) for t,b in edges]
            validate('sent', values*2, shifted)
            raw = b''.join(x.to_bytes(3, 'big') for x in values)
            self.assertEqual(capture(play(image('sent'), raw), span), (1, shifted))
