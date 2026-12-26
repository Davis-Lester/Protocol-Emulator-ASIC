"""Stage and test a source-only KV260 bundle. No network or board operations."""
import gzip
import io
import json
from pathlib import Path
import subprocess
import sys
import tarfile
import tempfile
from experiments.full_crc.study import code, wire, crc_hqx, root
from experiments.full_crc.rtl import digest

here = Path(__file__).resolve().parent
old = root / 'fpga/kv260'
base = '38cb31e6b459d493d30bfd337c1a469901118155'
name = 'kv260-full-crc-src'


def stage(folder):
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
    image = digest(b''.join(w.to_bytes(3,'big') for w in code))
    assert image == '277e2cde583fbfd672d7591174e99f946bd5dfc437ac0d5fc8d2d24a62569922'
    good = wire([0x123456,0xabcdef])
    def flip(mask):
        return (int.from_bytes(good,'big') ^ mask).to_bytes(8,'big')
    cases = dict(good=good, high_bad=flip(1<<63), low_bad=flip(0x89))
    assert crc_hqx(cases['high_bad'],0)>255 and 0<crc_hqx(cases['low_bad'],0)<256
    header = 'constexpr unsigned words[] = {' + ','.join(map(str,code)) + '};\n'
    for key,b in cases.items():
        header += 'constexpr uint8_t '+key+'[] = {'+','.join(map(str,b))+'};\n'
    write(dst/'packet_images.hpp',header)
    write(dst/'packet_cases.json',json.dumps(dict(image=image,asic=base,words=code,
          cases={k:v.hex() for k,v in cases.items()},signature='F3',caps='FF'),indent=2))
    files = {p.relative_to(folder).as_posix():digest(p.read_bytes())
             for p in sorted(folder.rglob('*')) if p.is_file()}
    write(folder/'BUNDLE_SHA256SUMS',''.join(h+'  '+k+'\n' for k,h in files.items()))
    files['BUNDLE_SHA256SUMS'] = digest((folder/'BUNDLE_SHA256SUMS').read_bytes())
    return files


def main():
    if not __debug__:
        raise RuntimeError('Assertions required')
    (root/'runs').mkdir(exist_ok=True)
    out = Path(tempfile.mkdtemp(prefix='full-crc-fpga-',dir=root/'runs'))
    print(out,flush=True)
    folder = out/name
    files = stage(folder)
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

if __name__=='__main__':
    main()
