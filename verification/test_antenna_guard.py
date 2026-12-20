"""A successful GDS flow must not hide nonzero or absent antenna results."""
import csv,subprocess,sys,tempfile,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
KEYS=('antenna__violating__nets','antenna__violating__pins','route__antenna_violation__count')
class AntennaGuard(unittest.TestCase):
 def check(self,rows):
  with tempfile.TemporaryDirectory() as d:
   p=Path(d)/'metrics.csv'
   with p.open('w',newline='') as f:
    w=csv.writer(f);w.writerow(['Metric','Value']);w.writerows(rows)
   return subprocess.run([sys.executable,str(ROOT/'scripts/check_antenna.py'),str(p)],stdout=subprocess.PIPE,stderr=subprocess.STDOUT).returncode
 def test_accept_zero(self):
  self.assertEqual(self.check([(k,'0.0') for k in KEYS]),0)
 def test_reject_incomplete_or_violating(self):
  for key in KEYS:
   for value in ['1','-1','NaN','unavailable']:
    with self.subTest(key=key,value=value):self.assertNotEqual(self.check([(k,value if k==key else '0') for k in KEYS]),0)
   self.assertNotEqual(self.check([(k,'0') for k in KEYS if k!=key]),0)
  self.assertNotEqual(self.check([(k,'0') for k in KEYS]+[(KEYS[0],'0')]),0)
if __name__=='__main__':unittest.main()
