import itertools,unittest
from pathlib import Path
from tools.tx_ops import *
from tools.assembler import assemble,disassemble,AssemblyError
from tools.serial_host import load
from verification.test_serial_v2_tools import Wire
from experiments.autonomous_tx.model import Config,compile_source,decode
class TxToolsTests(unittest.TestCase):
 def test_image_and_operand_roundtrip(self):
  s=(Path(__file__).resolve().parents[1]/'experiments/autonomous_tx/crc16_reply.asm').read_text()
  w=assemble(s,isa=2);self.assertEqual(len(w),45);self.assertEqual(w,compile_source(s));self.assertEqual(assemble(disassemble(w,isa=2),isa=2),w)
  with self.assertRaises(AssemblyError):assemble(s,isa=1)
  for op in range(16):
   for arg in range(256):
    value=TX_TAG|op<<16|arg<<8
    try:expected=decode(value)
    except ValueError:
     with self.assertRaises(ValueError):decode_tx(value)
    else:self.assertEqual(decode_tx(value),expected)
 def test_records_and_atomic_wire_commands(self):
  for width,parity,msb,stop,idle in itertools.product(range(5,9),['none','even','odd'],[False,True],[1,2],[0,1]):
   c=Config(width=width,parity=parity,msb=msb,stop_bits=stop,idle=idle)
   self.assertEqual(configuration(width=width,parity=parity,msb=msb,stop_bits=stop,idle=idle),c.pack())
  b=configuration();wire=Wire([(12,b'',0,b'\x02\x1f'),(0x13,b[:4],0,b''),(0x14,b[4:8],0,b''),(0x15,b[8:],0,b'')]);configure(wire,b)
  with self.assertRaises(StopIteration):next(wire.steps)
 def test_unsupported_or_bad_input_has_no_mutation(self):
  wire=Wire([(12,b'',0,b'\x02\x0f')])
  with self.assertRaises(OSError):configure(wire,configuration())
  with self.assertRaises(StopIteration):next(wire.steps)
  wire=Wire([(12,b'',0,b'\x02\x0f')])
  with self.assertRaises(OSError):load(wire,[encode_tx('TX_PUT')],half_period=10,fifo_timeout=64)
  with self.assertRaises(StopIteration):next(wire.steps)
  def nope(frame):self.fail('Invalid config reached host')
  for data in [b'',bytes(10),bytes([1,128,8,0,4,0,0,0,0,0])]:
   with self.assertRaises(ValueError):configure(nope,data)
if __name__=='__main__':unittest.main()
