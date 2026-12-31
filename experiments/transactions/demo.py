"""Offline packet-policy demo and portable program/loader export. No hardware access."""
import argparse
from hashlib import sha256
import json
import tempfile
from pathlib import Path

from .link import ROOT, Link, image, expected_ack, request, wave
from .swap import PAYLOAD, workload

HASHES = {
    56: '1f4fdb5c95bc0976df63343dc450c21851173f0fe9736a51530132702ea44ca2',
    64: '96cf3c8746cbed6771072f72f10767808da747826a67258290bcbf7fd784559a',
}


def packed(words):
    name = {56:'forward_drain', 64:'transaction'}[words]
    data = b''.join(w.to_bytes(3,'big') for w in image(name))
    if sha256(data).hexdigest() != HASHES[words]:
        raise ValueError('unexpected program identity')
    return data


def demo():
    cases,_ = workload()
    results=[]
    for case in cases:
        n=case['words']
        if case['first']:
            packed(n)
            link=Link('transaction' if n==64 else 'forward_drain')
        row=link.run(wave(bytes.fromhex(case['raw'])),case['tail'])
        i=len(results)%3
        response=expected_ack(1,PAYLOAD) if n==64 else b'\x5a'+request(1,PAYLOAD)[1:]
        assert row['ack']==(response if i else b'')
        assert row['spi']==(PAYLOAD if i and (i==1 or n==56) else b'')
        results.append(dict(words=n,event=['bad CRC','valid','retry'][i],
                            response=row['ack'].hex(),spi=row['spi'].hex()))
    assert results[:3]==results[6:]
    return results


def export(results):
    # Each host frame is a separate mode-0 CS assertion. The test vector
    # stores the request with dummy response clocks already appended.
    root=ROOT/'runs'
    root.mkdir(exist_ok=True)
    folder=Path(tempfile.mkdtemp(dir=root,prefix='policy-example-'))
    for n in HASHES:
        (folder/f'{n}.bin').write_bytes(packed(n))
    cases,vec=workload()
    actions=[]
    for line in vec:
        tag,h,bits,k,data,expected=line.split()
        if tag=='0':
            assert int(bits)%8==0
            actions.append(dict(host_mosi=data.zfill(int(bits)//4),
                                host_miso=expected.zfill(int(bits)//4),
                                half_clocks=int(h)))
        elif tag=='1':
            i=int(bits)
            actions.append(dict(uart_request=cases[i]['raw'],idle_clocks=cases[i]['tail'],
                                expected=results[i]))
    manifest=dict(format=1,sha256=HASHES,clock_hz=50000000,uart_bit_clocks=16,
                  spi_half_clocks=3,actions=actions)
    (folder/'example.json').write_text(json.dumps(manifest,indent=2))
    return folder


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('Enable assertions')
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--export',action='store_true',help='write images and example.json beneath runs/')
    args=parser.parse_args()
    rows=demo()
    print('Cycle model, separate initialization per program. No hardware connected.')
    print('Words  Request   SPI bytes  UART response (hex)')
    for row in rows:
        print(f"{row['words']:5}  {row['event']:8}  {len(row['spi'])//2:8}  {row['response'] or '-'}")
    if args.export:
        print(export(rows))
