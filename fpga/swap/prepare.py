"""Stage and test a source-only KV260 bundle. No network or board operations."""
import gzip
import io
import json
from pathlib import Path
import subprocess
import sys
import tarfile
import tempfile
from experiments.protocol_swap.replay import root, vectors, images, stats
from experiments.protocol_swap.gl import TRACE
from experiments.protocol_swap.score import audit
from experiments.full_crc.rtl import digest

here = Path(__file__).resolve().parent
old = root / 'fpga/kv260'
base = '0d47d21b24b805cc5ba14fdbbcfeb9e4c952407c'
name = 'kv260-swap-src'


def stage(folder, ref):
    dst = folder / 'fpga/kv260'
    dst.mkdir(parents=True)
    (folder / 'src').mkdir()
    def write(file, text):
        file.write_bytes(text.encode('ascii'))
    write(folder / 'SOURCE_REVISION', base+'\n')
    manifest = json.loads((root/'scripts/store_inputs.json').read_text())
    for path, expected in manifest.items():
        data = (root/path).read_bytes().replace(b'\r\n', b'\n')
        assert digest(data) == expected, path
        if path.endswith('.v'):
            (folder/path.replace('queued_transfer.v','queued_transfer.sv')).write_bytes(data)
    assert len(list((folder/'src').iterdir())) == 6
    for file in 'board.hpp spi.hpp linux_main.cpp sim_main.cpp check_packet_physical.tcl check_packet_clocks.tcl packet_physical.xdc'.split():
        write(dst/file, (old/file).read_text(encoding='utf8'))
    for file in ['kv260_packet.v','packet_demo.cpp','ece.sh','sim.py']:
        write(dst/file, (here/file).read_text())
    collect = (old/'collect.py').read_text().replace('"packet_cases.json",','"packet_cases.json", "kv260_packet.v",')
    write(dst/'collect.py',collect)
    sh = (old/'build.sh').read_text().split('echo "Build passed.')[0]
    sh = sh.replace('python3 "$src/packet_vectors.py" "$out"', 'cp "$src"/{packet_images.hpp,packet_cases.json,kv260_packet.v} "$out/"')
    assert 'packet_images.hpp' in sh
    write(dst/'build.sh',sh)
    tcl = (old/'build.tcl').read_text()
    tcl = tcl[:tcl.index('            set_property include_dirs [list $out]')] + """        }
        set initial 0x00000004
    }
    foreach name {protocol_core timed_rx protocol_spi protocol_emulator autonomous_tx} {
        add_files -norecurse [file join $root src $name.v]
    }
    add_files -norecurse [file join $root src queued_transfer.sv]
""" + tcl[tcl.index('    add_files -norecurse [file join $root fpga kv260 $fixture.v]'):]
    write(dst/'build.tcl',tcl)
    header, cases = generate(ref)
    write(dst/'packet_images.hpp',header)
    write(dst/'packet_cases.json',json.dumps(cases,indent=2))
    files = {p.relative_to(folder).as_posix():digest(p.read_bytes())
             for p in sorted(folder.rglob('*')) if p.is_file()}
    write(folder/'BUNDLE_SHA256SUMS',''.join(h+'  '+k+'\n' for k,h in files.items()))
    files['BUNDLE_SHA256SUMS'] = digest((folder/'BUNDLE_SHA256SUMS').read_bytes())
    return files


def main():
    if not __debug__:
        raise RuntimeError('Assertions required')
    (root/'runs').mkdir(exist_ok=True)
    out = Path(tempfile.mkdtemp(prefix='swap-fpga-',dir=root/'runs'))
    print(out,flush=True)
    folder = out/name
    files = stage(folder, Path(sys.argv[1]))
    subprocess.run([sys.executable,folder/'fpga/kv260/sim.py'],check=True)
    archive = out/(name+'.tar.gz')
    with gzip.GzipFile(str(archive),'wb',mtime=0) as gz, tarfile.open(fileobj=gz,mode='w') as t:
        for path,h in files.items():
            b=(folder/path).read_bytes()
            assert digest(b)==h
            info=tarfile.TarInfo(name+'/'+path)
            info.size=len(b)
            t.addfile(info,io.BytesIO(b))
    with tarfile.open(archive) as t:
        assert {f.name.split('/',1)[1]:digest(t.extractfile(f).read()) for f in t}==files
    line=digest(archive.read_bytes())+'  '+archive.name
    (out/(archive.name+'.sha256')).write_bytes((line+'\n').encode())
    print(line)


def generate(ref):
    """Encode peer clocks and project only externally visible gate events."""
    report=json.loads((ref/'report.json').read_text())
    assert report['passed'] and digest((ref/'trace.txt').read_bytes())==TRACE
    assert audit(ref)==report['result']
    rows=vectors()
    assert rows==(ref/'frames.vec').read_text().splitlines()
    assert [w for words in images for w in words]==[int(s,16) for s in (ref/'images.hex').read_text().splitlines()]
    marks={}
    pins={}
    run={}
    for line in (ref/'trace.txt').read_text().splitlines():
        key,p,t,*fields=line.split()
        p,t=int(p),int(t)
        if key=='PIN':
            oe,v=map(int,fields)
            pins[t]=oe<<8|v
        if key=='START':
            marks[int(fields[0])]=t
            run[t]=1
            if p==2:
                run[t+stats['cycles']]=0
        if key=='STOP':
            run[t]=0
    events=[]
    state=running=0
    for t in sorted(pins.keys()|run.keys()):
        state=pins.get(t,state)
        running=run.get(t,running)
        value=running<<16|state
        if not events or events[-1][1]!=value:
            events.append((t,value))
    assert len(events)==228 and events[-1][1]==0
    stream=[]
    elapsed=0
    samples=0
    def emit(n,v=12):
        nonlocal elapsed
        elapsed+=n
        while n:
            length=min(n,2047)
            if n-length==1:
                length-=1
            assert length>=2
            stream.append(length<<5|v)
            n-=length
    emit(14)
    for i,row in enumerate(rows,1):
        tag,h,bits,req,data,reply=row.split()
        tag,h,bits,req=map(int,(tag,h,bits,req))
        data,reply=int(data,16),int(reply,16)
        if tag==0:
            if i in marks:
                start=elapsed+(2*req-1)*h+3
                assert start==marks[i]
            for j in reversed(range(bits)):
                lo=8|((data>>j)&1)<<1
                emit(h,lo)
                emit(h,lo|1|((reply>>j)&1)<<4)
            samples+=bits
            emit(h,8)
            emit(h)
        elif tag==1:
            emit(start+bits-elapsed)
        elif tag==2:
            for b in data.to_bytes(6,'big'):
                for bit in [0,*((b>>j)&1 for j in range(8)),1]:
                    emit(435,4|bit<<3)
            emit(bits)
        elif tag==4:
            emit(64)
        else:
            assert tag==3
    stream.append(0)
    assert elapsed==3980576 and len(stream)==31075 and samples==14304
    controls=[next(i for i,(t,v) in enumerate(events) if t>begin and v&0xff00)
              for begin in marks.values()]
    header='struct Event { unsigned cycle,state; };\n'
    header+=f'constexpr unsigned cycles={elapsed},samples={samples};\n'
    header+='constexpr unsigned mutations[]={'+','.join(map(str,controls))+'};\n'
    header+='constexpr Event expected[]={'+','.join('{%d,%d}'%e for e in events)+'};\n'
    header+='constexpr uint16_t stimulus[]={\n'
    header+=''.join(','.join(map(str,stream[i:i+16]))+',\n' for i in range(0,len(stream),16))+'};\n'
    cases=dict(base=base,signature='F4',caps='FF',cycles=elapsed,samples=samples,
               tokens=len(stream),trace=TRACE,events=events,images=report['images'],result=report['result'])
    return header,cases


if __name__=='__main__':
    main()
