"""Run same-instance CRC reply-only -> UART/SPI forwarding in Questa or Icarus (RTL or routed queue netlist)."""
import argparse
import binascii
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / 'test' / 'reprogram'))
from tools.assembler import assemble
from pin_oracle import check as check_pins
from lifecycle_oracle import check as check_lifecycle


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def negative_controls(directory):
    """Mutate observed traces, requiring real checker failure (no new simulation)."""
    controls = {}
    events = json.loads((directory / 'forward/events.json').read_text())
    uart_bit = events['uart_frames'][0][0] + 435
    spi_edge = events['spi_frames'][0]['edges'][0]
    for mutation in ('uart_bit', 'spi_edge', 'reset'):
        target = Path(tempfile.mkdtemp(prefix='negative-' + mutation + '-', dir=directory))
        for arm in ('forward', 'reply_only'):
            (target / arm).mkdir()
            shutil.copyfile(directory / arm / 'trace.txt', target / arm / 'trace.txt')
        for name in ('inputs.json', 'audit.txt'):
            shutil.copyfile(directory / name, target / name)
        trace = target / ('audit.txt' if mutation == 'reset' else 'forward/trace.txt')
        rows = trace.read_text().splitlines()
        changed = False
        for index, line in enumerate(rows):
            fields = line.split()
            if fields[0] != 'P':
                continue
            cycle = int(fields[1])
            if mutation == 'uart_bit' and uart_bit <= cycle < uart_bit + 435:
                fields[2] = f'{int(fields[2], 16) ^ 2:02x}'
            elif mutation == 'spi_edge' and cycle == spi_edge:
                fields[2] = f'{int(fields[2], 16) ^ 8:02x}'
            elif mutation == 'reset' and not changed:
                fields[6] = '0'
            else:
                continue
            rows[index] = ' '.join(fields)
            changed = True
        if not changed:
            raise RuntimeError('negative mutation did not reach a sample')
        trace.write_text('\n'.join(rows) + '\n')
        try:
            phases = check_pins(target)
            lifecycle = check_lifecycle(target)
            rejected = any(p['status'] != 'PASS' for p in phases) or lifecycle['status'] != 'PASS'
        except AssertionError:
            rejected = True
        controls[mutation] = rejected
        if not rejected:
            raise RuntimeError(f'{mutation} mutation was accepted')
    return controls


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--icarus', action='store_true', help='use Icarus 13 for RTL or the queued gate image')
    parser.add_argument('--bin', type=Path, help='Questa executable directory; default PATH')
    parser.add_argument('--queued-gl', type=Path, metavar='NETLIST')
    parser.add_argument('--models', type=Path, help='CMOS5L simulation models')
    args = parser.parse_args()
    if bool(args.queued_gl) != bool(args.models):
        parser.error('specify both --queued-gl and --models')
    if not __debug__:
        parser.error('assertions must be enabled; do not use python -O')
    runs = ROOT / 'runs'
    runs.mkdir(exist_ok=True)
    directory = Path(tempfile.mkdtemp(prefix='questa-reprogram-', dir=runs))
    print(f'Run directory: {directory}', flush=True)
    report = {'result': 'FAIL', 'commands': [], 'pdk': 'not applicable: behavioral RTL',
              'commit': subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip(),
              'git_status': subprocess.check_output(['git', 'status', '--short'], cwd=ROOT, text=True)}
    started = time.monotonic()
    try:
        rtl = [ROOT / 'src' / (name + '.v') for name in (
            'protocol_emulator', 'protocol_spi', 'protocol_core', 'autonomous_tx',
            'timed_rx', 'queued_transfer')]
        if args.queued_gl:
            rtl = [(args.models / ('sg13cmos5l_' + suffix + '.v')).resolve()
                   for suffix in ['udp', 'stdcell']] + [args.queued_gl.resolve()]
        inputs = rtl + list((ROOT / 'test/reprogram').glob('*.*')) + [Path(__file__),
            ROOT / 'programs/crc16_reply_only.asm', ROOT / 'programs/crc16_forward_spi.asm']
        for folder in ('tools', 'model', 'experiments'):
            inputs += list((ROOT / folder).rglob('*.py'))
        report['input_sha256'] = {str(p.resolve()) if args.queued_gl else str(p.relative_to(ROOT)): digest(p) for p in inputs}
        expected = json.loads((ROOT / 'test/reprogram/images.json').read_text())
        report['images'] = {}
        for arm, name in [('reply_only', 'crc16_reply_only'), ('forward', 'crc16_forward_spi')]:
            words = assemble((ROOT / 'programs' / (name + '.asm')).read_text(), isa=2)
            identity = {'words': len(words), 'encoded_sha256': hashlib.sha256(
                b''.join(w.to_bytes(3, 'big') for w in words)).hexdigest()}
            if identity != expected[arm]:
                raise RuntimeError(f'{arm}: encoded program changed: {identity}')
            (directory / arm).mkdir()
            (directory / arm / 'image.hex').write_text(''.join(f'{w:06x}\n' for w in words))
            report['images'][arm] = identity
        body = bytes([1, 1, 0xfb])
        crc = binascii.crc_hqx(body, 0xffff)
        valid = [0xa5, *body, crc >> 8, crc & 255]
        bad = valid.copy()
        bad[-1] ^= 1
        case = {'seed': 243701, 'payload': 0xfb, 'valid': valid, 'bad': bad,
                'expected_reply': [0x5a, *body, crc >> 8, crc & 255]}
        (directory / 'inputs.json').write_text(json.dumps(case, indent=2))
        (directory / 'requests.hex').write_text(''.join(f'{b:02x}\n' for b in bad + valid))
        replay = (ROOT / 'test/reprogram/same_instance_tb.sv').read_text()
        if args.queued_gl:
            # RC1 wraps the engine in candidate. FOLD synthesizes the top directly.
            probes = set(re.findall(r'board\.\\candidate\.engine\.(\S+)', replay))
            nets = set(args.queued_gl.read_text().split())
            matches = [prefix for prefix in (r'\candidate.engine.', r'\engine.')
                       if probes and all(prefix + name in nets for name in probes)]
            if len(matches) != 1:
                raise RuntimeError('expected one complete set of gate replay probes')
            report['gate_probe_prefix'] = matches[0]
            replay = replay.replace(r'board.\candidate.engine.', 'board.' + matches[0])
        (directory / 'replay.sv').write_text(replay)
        defines = ['+define+QUEUED_GL', '+define+FUNCTIONAL', '+define+SIM'] if args.queued_gl else []
        if args.queued_gl:
            report['pdk'] = 'CMOS5L functional gate simulation'
        steps = [('vlib', ['work']), ('vlog', ['-sv', *defines, *map(str, rtl), 'replay.sv']),
                 ('vsim', ['-c', *([] if args.queued_gl else ['-voptargs=+acc']), '-onfinish', 'stop', 'replay', '-do',
                           'onerror {quit -code 1}; run -all; quit -code 0'])]
        if args.icarus:
            steps = [('iverilog', ['-g2012', *(d.replace('+define+', '-D') for d in defines),
                                   '-s', 'replay', '-o', 'sim', *map(str, rtl), 'replay.sv']),
                     ('vvp', ['sim'])]
        for tool, arguments in steps:
            if not args.icarus and time.monotonic() - started > 1200:
                raise TimeoutError('overall 20-minute execution cap')
            executable = tool + ('.exe' if os.name == 'nt' else '')
            binary = str(args.bin.resolve() / executable) if args.bin else shutil.which(executable)
            if not binary:
                raise RuntimeError(f'{executable} absent; specify --bin')
            command = [binary, *arguments]
            entry = {'argv': command, 'exit': None, 'log': tool + '.log'}
            report['commands'].append(entry)
            before = time.monotonic()
            try:
                proc = subprocess.run(command, cwd=directory, stdout=subprocess.PIPE,
                                      stderr=subprocess.STDOUT, timeout=5400 if tool == 'vvp' else 300)
                entry['exit'] = proc.returncode
                output = proc.stdout
            except subprocess.TimeoutExpired as exc:
                entry['exit'] = 124
                output = (exc.stdout or b'') + b'\nTIMEOUT'
            entry['elapsed_s'] = time.monotonic() - before
            (directory / (tool + '.log')).write_bytes(output)
            if entry['exit']:
                raise RuntimeError(f'{tool} failed: see {entry["log"]}')
        if 'PASS SAME INSTANCE STOP/RELOAD' not in (directory / ('vvp.log' if args.icarus else 'vsim.log')).read_text():
            raise RuntimeError('simulation completion marker absent')
        report['tool_versions'] = {
            tool: next((line for line in (directory / (tool + '.log')).read_text().splitlines()
                        if 'Questa' in line), 'see complete log')
            for tool in ('vlog', 'vsim')} if not args.icarus else {}
        if args.icarus:
            report['tool_versions'] = {tool: subprocess.check_output(
                [entry['argv'][0], '-V'], stderr=subprocess.STDOUT, text=True).splitlines()[0]
                for (tool, _), entry in zip(steps, report['commands'])}
        report['phases'] = check_pins(directory)
        report['lifecycle'] = check_lifecycle(directory)
        if any(p['status'] != 'PASS' for p in report['phases']):
            raise RuntimeError('pin policy checks failed')
        report['negative_trace_controls'] = negative_controls(directory)
        for name, identity in report['input_sha256'].items():
            if digest(ROOT / name) != identity:
                raise RuntimeError(f'input changed during run: {name}')
        report['result'] = 'PASS'
    except Exception as exc:
        report['error'] = f'{type(exc).__name__}: {exc}'
    finally:
        report['elapsed_s'] = time.monotonic() - started
        (directory / 'report.json').write_text(json.dumps(report, indent=2))
        hashes = {str(f.relative_to(directory)): digest(f) for f in directory.rglob('*')
                  if f.is_file() and f.name != 'SHA256SUMS.json'}
        (directory / 'SHA256SUMS.json').write_text(json.dumps(hashes, indent=2))
        if any(digest(directory / name) != identity for name, identity in hashes.items()):
            raise RuntimeError('saved artifact hash verification failed')
    print(report['result'] + ': ' + str(directory / 'report.json'))
    if report.get('error'):
        print(report['error'], file=sys.stderr)
    return 0 if report['result'] == 'PASS' else 1


if __name__ == '__main__':
    raise SystemExit(main())
