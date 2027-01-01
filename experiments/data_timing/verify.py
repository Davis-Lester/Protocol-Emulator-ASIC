"""Run matched clocks, payload and pin-contract sweeps. No physical tools."""
import json
from .study import CASES, ROOT, compare, run


def assess():
    records={k:compare(k,values) for k,values in CASES.items()}
    old=json.loads((ROOT.parents[1]/'docs/legacy/results/SEVEN_RC1_RESULTS.json').read_text())['images']
    dynamic=json.loads((ROOT.parents[1]/'docs/legacy/results/DYNAMIC_SENT_RESULTS.json').read_text())
    for k,arms in records.items():
        original=old[k] if k not in ("sent","compact") else dynamic['full' if k=='sent' else k]
        for key in ('words','sha256','cycles','retired'):
            assert original[key]==arms['rc1'][key],(k,key)
        assert arms['rc1']['cycles']==arms['proposed']['cycles']
        assert arms['proposed']['oe']==1
    totals={}
    for k,arms in records.items():
        count=0
        if k=='sent':
            vals=CASES[k]+[v<<(pos*4) for pos in range(6) for v in range(16)]
            vals += [((i*0x9e3779)^0x7555ab)&0xffffff for i in range(256)]
            patterns=[vals]
        elif k=='compact':
            patterns=[[v*0x111,4095-v*0x111] for v in range(16)]
        elif k=='nec':
            patterns=[[v,v^255,v^85,v^170] for v in range(256)]
        elif k=='ws2812':
            patterns=[[v,v^255,(v*73)&255] for v in range(256)]
        else:
            patterns=[[254,v] for v in range(256)]
        for values in patterns:
            results=compare(k,values)
            for arm,r in results.items():
                assert arms[arm]['sha256']==r['sha256']
                assert r['oe']==arms[arm]['oe']
            assert results['proposed']['cycles']==results['rc1']['cycles']
            count+=len(values) if k in ('sent','compact') else 1
        totals[k]=count
    return dict(frozen='f836a7217ee1b686746a577735406d408b306f35',profiles=records,frames=totals)


if __name__=='__main__':
    assert __debug__
    print(json.dumps(assess(),indent=2))
