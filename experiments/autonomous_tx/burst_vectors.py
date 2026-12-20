"""Additional host atomicity/wrap checks, separate from packet vectors."""
from pathlib import Path
import json
from experiments.autonomous_tx.rtl_vectors import Vectors
from experiments.autonomous_tx.model import Config
ROOT=Path(__file__).resolve().parents[2]
def main():
 out=ROOT/'runs/tx-rtl';out.mkdir(parents=True,exist_ok=True);v=Vectors(out/'burst-vectors.txt')
 try:
  e=v.setup([0x500000],Config(owner='host',bit_ticks=4))
  # Run rapidly while writing bursts to wrap both FIFO pointers repeatedly.
  for k in range(100):
   values=tuple((k*4+i)&255 for i in range(4));data=int.from_bytes(bytes(values),'big')
   # Four old slots must be free before the next atomic burst.
   v.idle(160);v.cmd(0x0a,4,data,host=values)
  v.idle(200);v.cmd(1)
  e=v.setup([0x500000],Config(owner='host',bit_ticks=1000))
  for k in range(8):v.cmd(0x0a,4,0x12345678,host=(0x12,0x34,0x56,0x78))
  assert len(e.tx_queue)==31
  v.cmd(0x0a,4,0xaabbccdd,host=(0xaa,0xbb,0xcc,0xdd),response=5<<56)
  v.cmd(7,1,0x99,host=(0x99,));assert len(e.tx_queue)==32
  v.cmd(7,1,0x88,host=(0x88,),response=5<<56)
  v.cmd(0x17,response=0x00040d2020010000)
  v.idle(330020);v.cmd(1)
  (out/'burst-vectors.json').write_text(json.dumps({'cycles':v.rows,'cases':'100 pointer-wrapping bursts, full atomic rejection, partial free rejection, status and drain'}))
 finally:v.file.close()
if __name__=='__main__':main()
