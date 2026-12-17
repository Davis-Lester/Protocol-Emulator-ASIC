"""Cross-check the public tools against the frozen independent encoding."""
import unittest
from pathlib import Path
from tools.assembler import assemble,disassemble,AssemblyError
from tools.byte_ops import *
from tools.serial_host import load
from verification.test_serial_v2_tools import Wire
from experiments.variable_packet.byte_isa import compile_source,decode as reference_decode
class ByteToolsTests(unittest.TestCase):
    def test_59_word_roundtrip_and_frozen_encoder(self):
        source=(Path(__file__).resolve().parents[1]/'experiments/variable_packet/crc16_reply.asm').read_text()
        words=assemble(source,isa=2)
        self.assertEqual(len(words),59);self.assertEqual(words,compile_source(source)[0])
        self.assertEqual(assemble(disassemble(words,isa=2),isa=2),words)
        with self.assertRaises(AssemblyError):assemble(source,isa=1)
    def test_all_operands_against_independent_decoder(self):
        for kind in range(16):
            for arg in range(256):
                word=BYTE_TAG|(kind<<16)|(arg<<8)
                try:want=reference_decode(word)
                except ValueError:
                    with self.assertRaises(ValueError):decode_byte(word)
                else:self.assertEqual(decode_byte(word),want)
    def test_preflight_requires_all_features_before_stop(self):
        for flags in (1,3,7,8,9,11,13,14):
            wire=Wire([(12,b'',0,bytes((1,flags)))])
            with self.assertRaises(OSError):load(wire,[encode_byte('CRC_INIT',1)],half_period=10,fifo_timeout=64)
            with self.assertRaises(StopIteration):next(wire.steps)
    def test_successful_load_with_capability(self):
        word=encode_byte('CRC_INIT',1)
        wire=Wire([(12,b'',0,b'\x01\x0f'),(1,b'',0,b''),(9,b'',0,b''),
            (13,b'\x00\x0a\x00\x40',0,b''),(12,b'',0,b'\x02\x0f'),
            (18,b'\x0b\xb8',0,b''),(5,b'\0',0,b''),(2,b'\x01',0,b''),
            (3,word.to_bytes(3,'big'),0,b''),(4,b'',0,b'')])
        load(wire,[word],half_period=10,fifo_timeout=64)
        with self.assertRaises(StopIteration):next(wire.steps)
    def test_reserved_images_never_touch_host(self):
        def exchange(frame):self.fail('Invalid image reached transport')
        for word in (BYTE_TAG|256,encode_byte('CRC_FEED')|0x300):
            with self.assertRaises(ValueError):load(exchange,[word],half_period=10,fifo_timeout=64)
if __name__=='__main__':unittest.main()
