"""Run full per-tick traces and compare to accelerated execution."""
import json
from .study import CASES, compare, run


def verify():
    for k,values in CASES.items():
        for arm in compare(k,values):
            measured=run(k,arm,values,fast=False,feedback=arm!='proposed')
            assert measured==run(k,arm,values,fast=True,feedback=arm!='proposed')
            print(k,arm,json.dumps(measured[0]),flush=True)


if __name__=='__main__':
    assert __debug__
    verify()
