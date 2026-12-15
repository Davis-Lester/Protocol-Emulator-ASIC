"""Independent wire-level packet oracle and board fixture ROM generator."""
import json
from pathlib import Path
import sys
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from tools.assembler import assemble

def cases():
    result=[]
    def new(name,period=174):
        result.append(dict(name=name,period=period,wire=[],replies=[]))
    def raw(values,gap=8000,bad=-1,spacing=25):
        for i,value in enumerate(values):
            result[-1]['wire'].append((value,int(i!=bad),gap if i==len(values)-1 else spacing))
    def packet(value,command=1,valid=True):
        raw([0xa5,command,value,command^value],gap=5000)
        if valid: result[-1]['replies'].extend([value,command^value])
    new('all-payloads')
    for value in range(256): packet(value)
    new('bad-checksum-recovery')
    for value in range(16):
        raw([0xa5,1,value,(1^value)^0x80]); packet(value)
    new('junk-command-recovery')
    for value in range(8):
        raw([0x55,0,0xff,0xa5,0x7e,value,0x7e^value]); packet(value)
    new('truncation-recovery')
    for length in range(1,4):
        raw([0xa5,1,0x55][:length]); packet(length)
    new('bad-stop-recovery')
    for index in range(4):
        raw([0xa5,1,0x55,0x54],bad=index); packet(index)
    for period in (168,181):
        new('baud-'+str(period),period)
        for value in range(64): packet(value)
    new('receive-pressure-recovery')
    # First reply blocks the interpreter while the independent RX FIFO fills.
    raw([0xa5,1,0x55,0x54],gap=25)
    result[-1]['replies'].extend([0x55,0x54])
    raw([0]*64,spacing=0,gap=12000)
    for value in range(8): packet(value)
    new('checker-negative-control')
    for value in range(16): packet(value)
    new('reloaded-command-two')
    for value in range(16): packet(value,command=2)
    new('reject-command-two')
    for value in range(8): packet(value,command=2,valid=False)
    new('reject-command-one')
    for value in range(8): packet(value,valid=False)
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
    function('source_start',16,starts)
    function('source_length',16,lengths)
    function('reply_start',16,expected_starts)
    function('reply_length',16,[len(c['replies']) for c in data])
    function('bit_period',16,[c['period'] for c in data])
    (out/'packet_vectors.vh').write_text('\n'.join(lines)+'\n')
    source=(ROOT/'programs/packet_uart_reply.asm').read_text()
    programs=[assemble(source,isa=2),assemble(source.replace('BRRX 1, handler0','BRRX 2, handler0')
               .replace('XOR_RX_IMM 1','XOR_RX_IMM 2'),isa=2)]
    assert all(len(p)==35 for p in programs)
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
