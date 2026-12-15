import unittest
from pathlib import Path

from tools.assembler import AssemblyError,assemble,disassemble
from tools.serial_host import load
from verification.test_serial_v2_tools import Wire
from experiments.serial_rx.packet_exchange import exchange_program


class PacketInterfaceTests(unittest.TestCase):
    def test_exact_35_word_assessed_image(self):
        root=Path(__file__).resolve().parents[1]
        words=assemble((root/'programs/packet_uart_reply.asm').read_text(encoding='utf-8'),isa=2)
        assessed,meta,_=exchange_program(reuse=True,recover=True)
        self.assertEqual(len(words),35)
        self.assertEqual(words,assessed)
        self.assertEqual(assemble(disassemble(words,isa=2),isa=2),words)

    def test_literal_bounds_and_round_trip(self):
        for value in range(256):
            words=assemble(f'XOR_RX_IMM {value}\nHALT',isa=2)
            self.assertEqual(words,[0xE0003A|value<<8,0])
            self.assertEqual(assemble(disassemble(words,isa=2),isa=2),words)
        for source in ('XOR_RX_IMM -1','XOR_RX_IMM 256','XOR_RX_IMM','RX_DISCARD 1'):
            with self.assertRaises(AssemblyError):assemble(source,isa=2)

    def test_branch_encodings_and_legacy_guards(self):
        for op,base in [('BR_TX_RX',0xE0004A),('RX_OR',0xE0000E),('RX_OR_IDLE',0xE0004E)]:
            words=assemble(f'{op} done\nHALT\ndone: RX_DISCARD',isa=2)
            self.assertEqual(words,[base|2<<8,0,0xE0001E])
            self.assertEqual(assemble(disassemble(words,isa=2),isa=2),words)
            for source in (f'{op} 3',f'{op} -1',f'{op} 0, 0'):
                with self.assertRaises(AssemblyError):assemble(source,isa=2)
            with self.assertRaises(AssemblyError):assemble(f'{op} 0',isa=1)
        for source in ('XOR_RX_IMM 1','RX_DISCARD'):
            with self.assertRaises(AssemblyError):assemble(source,isa=1)

    def test_reserved_operand_bits_reject(self):
        for word in (0xE1003A,0xE0404A,0xE0008E,0xE0011E,0xE0000A,0xE0001A,0xE0002A):
            with self.assertRaises(AssemblyError):disassemble([word,0],isa=2)

    def test_preflight_rejects_before_any_mutation(self):
        for features in (1,3,5):
            wire=Wire([(12,b'',0,bytes((1,features)))])
            with self.assertRaisesRegex(OSError,'Packet'):
                load(wire,assemble('XOR_RX_IMM 1',isa=2),half_period=10,fifo_timeout=64)
            with self.assertRaises(StopIteration):next(wire.steps)

    def test_loader_configures_timeout_and_loads(self):
        word=0xE0013A
        wire=Wire([(12,b'',0,b'\x01\x07'),(1,b'',0,b''),(9,b'',0,b''),
            (13,b'\x00\x0a\x00\x40',0,b''),(12,b'',0,b'\x02\x07'),
            (18,b'\x04\xd2',0,b''),(5,b'\0',0,b''),(2,b'\x01',0,b''),
            (3,word.to_bytes(3,'big'),0,b''),(4,b'',0,b'')])
        load(wire,[word],half_period=10,fifo_timeout=64,packet_timeout=1234)
        with self.assertRaises(StopIteration):next(wire.steps)

    def test_bad_timeout_never_touches_device(self):
        def exchange(frame):self.fail('validation must precede device access')
        for value in (0,65536,-1,True,1.5):
            with self.assertRaises(ValueError):
                load(exchange,[0],half_period=10,fifo_timeout=64,packet_timeout=value)


if __name__=='__main__':unittest.main()
