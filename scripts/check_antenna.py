"""Require zero final routed antenna counts; missing results fail closed."""
import argparse,csv
from decimal import Decimal,InvalidOperation
KEYS=('antenna__violating__nets','antenna__violating__pins','route__antenna_violation__count')
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('metrics_csv');a=p.parse_args()
 with open(a.metrics_csv,newline='',encoding='utf-8') as f:rows=list(csv.DictReader(f))
 ok=True
 for key in KEYS:
  found=[row['Value'] for row in rows if row['Metric']==key]
  try:clean=len(found)==1 and Decimal(found[0])==0
  except (InvalidOperation,ValueError):clean=False
  print(f'{key}: {found if found else "missing"} '+('PASS' if clean else 'FAIL'))
  ok &= clean
 return 0 if ok else 1
if __name__=='__main__':raise SystemExit(main())
