"""Software-only transfer scheduling study. No production ISA or RTL changes.

Proposed paths are byte-completion scheduling models, not physical wire models.
Clocked SPI may hold a completed byte in its shift register and pause SCK
between bytes until RX space exists; UART arrivals cannot be backpressured.
"""
from collections import deque
from dataclasses import dataclass
import argparse, hashlib, json, platform, subprocess, sys
from pathlib import Path
from experiments.programmable_serial.engine import SerialEngine
from tools.isa_v2 import SerialWord
from tools.assembler import assemble

ROOT = Path(__file__).resolve().parents[2]
HZ = 20_000_000

@dataclass
class Events:
    """Level readiness plus sticky errors; arrivals dominate same-cycle ACK."""
    errors: int = 0
    def step(self, *, ack=0, raised=0, rx_count=0, tx_free=0, busy=False):
        self.errors = (self.errors & ~ack) | raised
        return self.errors | (bool(rx_count) << 0) | (bool(tx_free) << 1) | (int(not busy) << 2)
    def reset(self):
        self.errors = 0

def schedule(*, period, cost, depth, count=256, protocol='spi', policy='event', blackout=0):
    """One processing CPU, one independent byte transfer unit; finite offered burst.

    Completion first frees CPU work, then wire arrival pushes, then software
    observes readiness. FIFO depth excludes an in-flight byte. Poll = 3-cycle
    loop; event dispatch = 2 cycles. Two contexts alternate instruction slots.
    Cost excludes queue pop (1) and loop branch (1). Completion queue preserves
    exact byte sequence, unlike sticky completion flags. Blackout starts at t=0.
    """
    if min(period,depth,count)<1 or cost<0 or blackout<0: raise ValueError('configuration')
    if protocol not in ('spi','uart') or policy not in ('blocking','poll','event','contexts'): raise ValueError('profile')
    q=deque(); completed=[]; dropped=[]; lat=[]
    due=period; seq=0; active=None; cpu_until=0; now=0; next_poll=0
    peak=paused=cpu_work=dispatch=0; wakeups=0
    stop=count*(period+2*cost+blackout+100)+1000
    while now<stop:
        if active is not None and now==cpu_until:
            index,arrival=active; completed.append(index);lat.append(now-arrival);active=None
            if policy=='blocking': due=now+period
        if seq<count and now==due:
            # Blocking context cannot shift and process concurrently.
            if len(q)==depth:
                if protocol=='uart': dropped.append(seq);seq+=1;due+=period
                else: due+=1;paused+=1
            else:
                q.append((seq,now));seq+=1;peak=max(peak,len(q));due+=period
                if policy=='blocking': due=stop+1
        if active is None and now>=blackout and q:
            if policy=='poll' and now<next_poll:
                pass
            else:
                dispatch_cycles=2 if policy in ('event','contexts') else 0
                active=q.popleft(); work=(cost+2)*(2 if policy=='contexts' else 1)
                cpu_until=now+work+dispatch_cycles;cpu_work+=work;dispatch+=dispatch_cycles;wakeups+=1
        if policy=='poll' and active is None and now>=blackout and now>=next_poll:
            next_poll=now+3;dispatch+=3
        if seq==count and not q and active is None: break
        now+=1
    else: raise AssertionError('deadlock')
    assert completed==sorted(completed) and len(set(completed+dropped))==count
    assert sorted(completed+dropped)==list(range(count))
    return dict(protocol=protocol,policy=policy,period=period,cost=cost,depth=depth,offered=count,
                completed=len(completed),lost=len(dropped),cycles=now,queue_peak=peak,paused_cycles=paused,
                bytes_per_second=len(completed)*HZ/now,wire_utilization=len(completed)*period/now,
                processing_cycles=cpu_work,dispatch_or_poll_cycles=dispatch,wakeups=wakeups,
                max_completion_latency_cycles=max(lat,default=0),sequence_exact=not dropped,
                host_operations_during_execution=0)

def relay(*, incoming=1740, outgoing=1740, rx_depth=2, tx_depth=32, count=512, cost=68):
    """Unpaced UART relay, bounded CPU and TX queues; CPU holds on TX full."""
    if min(incoming,outgoing,rx_depth,tx_depth,count,cost)<1:raise ValueError('relay config')
    rx=deque();tx=deque();work=None;wire=None;done=[];lost=[];lat=[];rp=tp=stall=0
    for t in range((count+1)*(incoming+outgoing+cost)):
        if wire and t==wire[0]:
            _,index,arrival=wire;done.append(index);lat.append(t-arrival);wire=None
        if work and t>=work[0]:
            if len(tx)<tx_depth:
                _,index,arrival=work;tx.append((index,arrival));work=None;tp=max(tp,len(tx))
            else:stall+=1
        if t and t%incoming==0 and t//incoming<=count:
            index=t//incoming-1
            if len(rx)==rx_depth:lost.append(index)
            else:rx.append((index,t));rp=max(rp,len(rx))
        if work is None and rx:
            index,arrival=rx.popleft();work=(t+cost,index,arrival)
        if wire is None and tx:
            index,arrival=tx.popleft();wire=(t+outgoing,index,arrival)
        if t>=count*incoming and not rx and not tx and work is None and wire is None:break
    else:raise AssertionError('relay deadlock')
    assert done==sorted(set(done)) and sorted(done+lost)==list(range(count))
    return dict(incoming=incoming,outgoing=outgoing,rx_depth=rx_depth,tx_depth=tx_depth,
                offered=count,replied=len(done),lost=len(lost),rx_peak=rp,tx_peak=tp,
                enqueue_stall_cycles=stall,cycles=t,max_end_to_end_latency_cycles=max(lat),
                bytes_per_second=len(done)*HZ/t,host_operations_during_execution=0)


def calibrate():
    rows=[]
    for h in (3,10,50):
        for mode in range(4):
            spec=SerialWord(clock=3,tx=1,rx=2,bits=8,msb=True,cpol=bool(mode&2),cpha=bool(mode&1))
            e=SerialEngine(h,65535);e.load_program([spec.encode(),0]);e.write_tx(0xa5);e.start()
            start=None;end=None
            for _ in range(16*h+10):
                row=e.tick(4)
                if e._transfer is not None and start is None:start=e.cycle
                if row.retired and row.pc_before==0:end=e.cycle;break
            assert end is not None and e.read_rx()==255
            assert end-start==16*h+(2 if mode&1 else 0)
            rows.append(dict(half_period=h,mode=mode,admission_to_retirement_cycles=end-start,
                             instruction_ticks=end,rx=255))
    return rows

def host_cost(n=256,burst=4,host_hz=1_000_000):
    """Exact current command framing, excluding polls and adapter latency.
    WRITE_TX burst B: B+4 wire bytes; READ_RX B: B+5 wire bytes.
    """
    chunks=[min(burst,n-i) for i in range(0,n,burst)]
    wire=sum(2*b+9 for b in chunks)
    return dict(bytes_each_direction=n,burst=burst,commands=2*len(chunks),spi_wire_bytes=wire,
                spi_clocks=8*wire,wire_seconds=8*wire/host_hz,
                maximum_payload_bytes_per_second_each_direction=n*host_hz/(8*wire),
                excluded='status polls, setup, USB/OS latency; lower bound on overhead')

def programs():
    # These are actual existing ISA programs, not a made-up instruction count.
    packed='OUT 0x0b, 1\nOE 0x0b, 0x0b\nloop:\nOUT 1, 0\nSERIAL P3, P1, P2, 8, MSB, 0, FIFO, FIFO\nOUT 1, 1\nJMP loop'
    words=assemble(packed,isa=2)
    return dict(current_bitbang_spi_words=len(assemble((ROOT/'programs/spi_mode0.asm').read_text(),isa=2)),
                current_packed_spi_words=len(words),current_autonomous_crc_words=len(__import__('experiments.autonomous_tx.model',fromlist=['compile_source']).compile_source((ROOT/'experiments/autonomous_tx/crc16_reply.asm').read_text())),
                packed_source=packed,packed_image=[f'{w:06x}' for w in words],
                proposed_symbolic_kernels={
                    'queued_spi':['OUT idle','OE pins','XFER_SUBMIT profile,length','EVENT_WAIT RX_OR_ERROR','XFER_POP','PROCESS','BR_COUNT loop','XFER_DRAIN','HALT'],
                    'uart_relay':['EVENT_WAIT RX_OR_ERROR','GET_TIMED_RX','PROCESS','TX_RX','JMP loop']},
                note='PROCESS is workload-dependent. Proposed mnemonics have no allocated encoding or implemented cycle model; symbolic kernel sizes are not encoded-program fit claims.')

def run():
    rows=[]
    for protocol,period in [('spi',160),('spi',48),('uart',1740)]:
        for cost in (8,64,160,512,2000):
            for depth in (2,4,8,16,32):
                for policy in ('blocking','poll','event','contexts'):
                    # UART blocking baseline is not physically meaningful with independent RX.
                    if protocol=='uart' and policy=='blocking':continue
                    rows.append(schedule(period=period,cost=cost,depth=depth,protocol=protocol,policy=policy))
    blackouts=[]
    for protocol,period in [('spi',160),('uart',1740)]:
        for blackout in (0,1000,10000):
            for depth in (2,4,8,16,32):
                r=schedule(period=period,cost=64,depth=depth,blackout=blackout,protocol=protocol)
                r['blackout_cycles']=blackout;blackouts.append(r)
    # Long stream and independent throughput/storage bounds, including a deliberate overload.
    long=[schedule(period=t,cost=c,depth=d,count=2048,protocol=p) for p,t in [('spi',160),('uart',1740)] for c in (64,t,2000) for d in (2,32)]
    for r in rows+blackouts+long:
        if r['protocol']=='spi':assert r['lost']==0
        if r['policy']=='event' and r['cost']+4<=r['period'] and r.get('blackout_cycles',0)==0:assert r['lost']==0
    host=[host_cost(burst=b) for b in (1,2,4)]
    # Bulk API is an explicit alternative, not silently substituted for today's protocol.
    bulk=dict(proposed=True,bytes_each_direction=256,commands=2,spi_wire_bytes=2*256+9,
              host_hz_required_for_1MHz_spi=8*(2*256+9)/(256/125000))
    return dict(result='PASS software scheduling/calibration only',model_only=True,
                source_commit=subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip(),
                python=sys.version,platform=platform.platform(),clock_hz=HZ,calibration=calibrate(),
                rows=rows,blackouts=blackouts,long_streams=long,current_host=host,
                relay=[relay(outgoing=o,rx_depth=r,tx_depth=d,count=512) for o in (1680,1740,1810) for r,d in [(2,4),(2,32),(8,32)]]+[relay(outgoing=1810,rx_depth=8,tx_depth=32,count=2048)],proposed_bulk=bulk,
                programs=programs(),buffer_bits=[dict(depth=d,rx_data_bits=8*d,paired_tx_rx_data_bits=16*d,
                    note='excludes shift registers, pointers, counters, descriptors, flags and implementation overhead') for d in (2,4,8,16,32)],
                limits=['No RTL, synthesis, GDS or KV260 run','Scheduling model assumes prefetched TX and bounded PROCESS cost; no packet parser or physical timing is simulated in proposed paths','20 MHz is an analysis operating point, not a new Fmax claim','SPI is controller only; target mode/USB/RMII are outside this study'])

if __name__=='__main__':
    if not __debug__:raise SystemExit('Assertions required')
    parser=argparse.ArgumentParser();parser.add_argument('--output',type=Path,default=ROOT/'runs/full-duplex/results.json');args=parser.parse_args()
    result=run();result['command']='python -B -m experiments.full_duplex.study'
    result['source_sha256']={str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in [Path(__file__),ROOT/'experiments/programmable_serial/engine.py',ROOT/'tools/isa_v2.py',ROOT/'tools/assembler.py']}
    args.output.parent.mkdir(parents=True,exist_ok=True);args.output.write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8');print(result['result'],len(result['rows']),'sweep rows')
