import unittest
from pathlib import Path
from tools.assembler import assemble,disassemble
from tools import queued_ops as q
from experiments.full_duplex_isa.model import Profile,compile_source as private_compile
from experiments.full_duplex_isa.verify import SPI_BRIDGE,COUNTED,UART_RELAY
class QueuedToolsTests(unittest.TestCase):
 def test_compiler_identity(self):
  for s in [SPI_BRIDGE,COUNTED,UART_RELAY]:
   w=assemble(s,isa=2);self.assertEqual(w,private_compile(s));self.assertEqual(assemble(disassemble(w,isa=2),isa=2),w)
 def test_crc53_public_assembler(self):
  source='\n'.join('XFER_IMM '+str(i) for i in range(8))+'\n'+Path('experiments/autonomous_tx/crc16_reply.asm').read_text()
  words=assemble(source,isa=2);self.assertEqual(len(words),53);self.assertEqual(words,private_compile(source))
  self.assertEqual(assemble(disassemble(words,isa=2),isa=2),words)
 def test_profile_identity(self):self.assertEqual(q.configuration(),Profile().pack())
 def test_invalid_before_io(self):
  def exchange(_):self.fail('unexpected IO')
  with self.assertRaises(ValueError):q.configure(exchange,bytes(10))
  with self.assertRaises(ValueError):q.put(exchange,[256])
  with self.assertRaises(ValueError):q.pop(exchange,5)
 def test_staged_config_and_capability(self):
  calls=[]
  def exchange(frame):
   calls.append(bytes(frame));out=bytearray(len(frame));i=2+frame[1];out[i+1]=2 if frame[0]==12 else 0
   if frame[0]==12:out[i+2:i+4]=bytes([2,32])
   return out
  q.configure(exchange,q.configuration());self.assertEqual([x[0] for x in calls],[12,24,25,26])
  self.assertEqual(calls[-1][2:4],bytes([8,8]))
 def test_missing_capability(self):
  def exchange(frame):return bytes([0,0,0,2,2,0])
  with self.assertRaises(OSError):q.configure(exchange,q.configuration())
if __name__=='__main__':unittest.main()
