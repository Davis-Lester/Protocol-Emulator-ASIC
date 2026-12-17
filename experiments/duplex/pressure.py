"""Extra pressure/resource analysis; run the base study first."""
from pathlib import Path
import hashlib,json,sys,subprocess
from experiments.duplex.study import ROOT, trial, CHAR, WORDS, LABELS
from tools.assembler import assemble

def main():
    path=ROOT/'runs/duplex/results.json';base=json.loads(path.read_text())
    assert base['result']=='PASS'
    for name,digest in base['source_sha256'].items():assert hashlib.sha256((ROOT/name).read_bytes()).hexdigest()==digest
    rows={}
    cases=[('rx16',8,16,0),('tx16',8,2,16),('tx18',8,2,18),('tx24',8,2,24),('tx32',8,2,32),('long_rx24',32,24,0),('long_tx32',32,2,32)]
    for name,count,rx,tx in cases:
        rows[name]=trial([16]*count,depth=rx,tx_depth=tx)
        print(name,rows[name]['replies'],'/',count,flush=True)
    assert rows['long_tx32']['all_replies_exact']
    # Fully queued next requests remove wire idle; spacing measures program demand.
    services={}
    for name,n in [('empty',0),('medium',8),('maximum',16)]:
        row=base['rows'][name+'_rx64_tx0'];lat=row['first_reply_latency_from_request_end_cycles']
        wire=(n+5)*CHAR;spacing=[wire+b-a for a,b in zip(lat,lat[1:])]
        assert len(set(spacing))==1
        service=spacing[0]
        services[name]={'wire_cycles_per_packet':wire,'saturated_program_cycles_per_packet':service,
            'maximum_program_packets_per_second':20_000_000/service,'wire_packets_per_second':20_000_000/wire,
            'backlog_growth_bytes_per_packet':(service-wire)/CHAR,
            'finite_fifo_cannot_sustain_line_rate':service>wire}
    # Pure arithmetic bound: positive ingress-egress imbalance has no finite cure.
    skew={}
    for ticks in [168,174,181]:
        excess=20_000_000/(ticks*10)-20_000_000/CHAR
        skew[str(ticks)]={'excess_input_bytes_per_second':excess,'32_byte_extra_storage_seconds':32/excess if excess>0 else None}
    result={'model_only':True,'result':'PASS','rows':rows,'service_bounds':services,'baud_bounds':skew,
        'program_comparison':{'existing_words':len(WORDS),'enqueue_symbolic_words':LABELS['uart'],
        'separate_tx_program_words':len(assemble((ROOT/'programs/uart_fifo_tx.asm').read_text())),
        'two_context_raw_word_sum':LABELS['uart']+len(assemble((ROOT/'programs/uart_fifo_tx.asm').read_text())),
        'note':'50/63 counts assume a one-word enqueue and omit unused shared UART subroutine; no encoding or two-context scheduler is implemented'},
        'byte_storage_only_bits':{'current_payload16_rx2':144,'payload16_rx24':320,'payload16_rx2_tx18_plus_shift':296,'payload16_rx2_tx32_plus_shift':408},
        'command':'python -B -m experiments.duplex.pressure','source_commit':subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip(),
        'source_sha256':{str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in [Path(__file__),ROOT/'experiments/duplex/study.py',ROOT/'programs/uart_fifo_tx.asm']},
        'base_result_sha256':hashlib.sha256(path.read_bytes()).hexdigest()}
    (ROOT/'runs/duplex/pressure.json').write_text(json.dumps(result,indent=2)+'\n')
if __name__=='__main__':main()
