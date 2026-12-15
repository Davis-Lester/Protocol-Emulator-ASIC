"""Independent wire-level packet oracle and board fixture ROM generator."""
import json
from pathlib import Path
import sys
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from tools.assembler import assemble

def cases():
    import binascii
    result=[]
    def new(name,period=174):
        result.append(dict(name=name,period=period,wire=[],replies=[],first=[]))
    def raw(values,gap=45000,bad=-1,spacing=25):
        for i,value in enumerate(values):
            result[-1]['wire'].append((value,int(i!=bad),gap if i==len(values)-1 else spacing))
    def request(payload,command=1):
        body=[command,len(payload),*payload]
        crc=binascii.crc_hqx(bytes(body),0xffff)
        return [0xa5,*body,crc>>8,crc&255]
    def packet(payload,command=1,valid=True,gap=45000):
        values=request(payload,command)
        raw(values,gap=gap)
        if valid:
            result[-1]['first'].append(len(result[-1]['replies']))
            result[-1]['replies'].extend([0x5a,*values[1:]])
    def payload(n): return [(i*73+n)&255 for i in range(n)]
    new('all-lengths')
    for n in range(17): packet(payload(n))
    new('bad-crc-recovery')
    for index in (-1,-2):
        values=request([0,0xa5,255]);values[index]^=1
        raw(values,gap=8000);packet([0,0xa5,255])
    new('junk-command-recovery')
    raw([0x55,0xff,0],gap=8000)
    raw(request([0xa5],2),gap=8000);packet([0xa5])
    for n in (17,255):
        raw([0xa5,1,n],gap=8000);packet([])
    new('truncation-recovery')
    values=request(payload(16))
    for n in range(1,len(values)):
        raw(values[:n],gap=8000);packet([n])
    new('bad-stop-recovery')
    for index in range(len(values)):
        raw(values,gap=8000,bad=index);packet([index])
    for period in (168,181):
        new('baud-'+str(period),period)
        for n in range(17):packet(payload(n))
    new('receive-pressure-recovery')
    packet(payload(16),gap=25)
    raw([0]*64,spacing=0,gap=45000)
    for data in ([],[0]*16,[255]*16,[165]*16):packet(data)
    new('checker-negative-control')
    for n in range(17):packet(payload(n))
    new('reloaded-command-two')
    for n in range(17):packet(payload(n),command=2)
    new('reject-command-two')
    for n in (0,1,16):packet(payload(n),command=2,valid=False)
    new('reject-command-one')
    for n in (0,1,16):packet(payload(n),valid=False)
    return result

def generate(out):
    out.mkdir(parents=True,exist_ok=True)
    data=cases()
    lines=[]
    def function(name,width,items):
        lines.extend([f'function [{width-1}:0] {name}(input [15:0] index);',
                      '    begin case(index)'])
        lines.extend(f"        16'd{i}: {name} = {width}'d{v};" for i,v in enumerate(items))
        lines.extend([f"        default: {name} = {width}'d0;",'    endcase end','endfunction'])
    starts=[]; lengths=[]; expected_starts=[]; wire=[]; expected=[]
    for case in data:
        starts.append(len(wire)); lengths.append(len(case['wire']))
        expected_starts.append(len(expected))
        wire.extend((gap<<9)|(stop<<8)|byte for byte,stop,gap in case['wire'])
        expected.extend(case['replies'])
    function('source_rom',25,wire)
    function('reply_rom',8,expected)
    function('reply_first',1,[int(i in c['first']) for c in data for i in range(len(c['replies']))])
    function('source_start',16,starts)
    function('source_length',16,lengths)
    function('reply_start',16,expected_starts)
    function('reply_length',16,[len(c['replies']) for c in data])
    function('bit_period',16,[c['period'] for c in data])
    (out/'packet_vectors.vh').write_text('\n'.join(lines)+'\n')
    source=(ROOT/'experiments/variable_packet/crc16_reply.asm').read_text()
    programs=[assemble(source,isa=2),assemble(source.replace('BRRX 1, length','BRRX 2, length')
               .replace('CRC_FEED_IMM 1','CRC_FEED_IMM 2').replace('LOAD_TX 1','LOAD_TX 2'),isa=2)]
    assert all(len(p)==59 for p in programs)
    header=['// Generated from the exact candidate and an independently specified wire oracle.']
    for i,words in enumerate(programs):
        header.append(f'static constexpr uint32_t packet_program_{i}[] = {{'+','.join(hex(w) for w in words)+'};')
    header.append('struct PacketCase { const char *name; unsigned sent, replies; };')
    header.append('static constexpr PacketCase packet_cases[] = {')
    header.extend('    {"%s",%d,%d},'%(c['name'],len(c['wire']),len(c['replies'])) for c in data)
    header.append('};')
    (out/'packet_images.hpp').write_text('\n'.join(header)+'\n')
    (out/'packet_cases.json').write_text(json.dumps(data,indent=2)+'\n')

if __name__=='__main__': generate(Path(sys.argv[1]))
