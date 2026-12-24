"""Independent saved-pin checks for the one-byte stop/reprogram regression."""
from pathlib import Path
import json, binascii, hashlib, subprocess

def check(directory):
    p = Path(directory)
    results = []
    case = json.loads((p / 'inputs.json').read_text())
    for arm in ['forward', 'reply_only']:
        d = p / arm
        marks = {}
        rx = []
        frames = []
        uf = []
        uart = []
        rows = []
        frame = None
        due = None
        slot = 0
        acc = 0
        lasttx = 1
        lastcs = 1
        lastclk = 0
        errors = []
        faults = []
        for line in (d / 'trace.txt').read_text().splitlines():
            s = line.split()
            tag = s[0]
            if tag == 'RX':
                rx.append({'cycle': int(s[1]), 'byte': int(s[2], 16)})
                continue
            if tag != 'P':
                marks.setdefault(tag, []).append(int(s[1]))
                continue
            c = int(s[1])
            v, oe, st = [int(x, 16) for x in s[2:]]
            tx = v >> 1 & 1 if oe & 2 else 1
            cs = v >> 6 & 1 if oe & 64 else 1
            clk = v >> 3 & 1 if oe & 8 else 0
            mosi = v >> 4 & 1
            rows.append((c, tx, cs, clk))
            if st & 4:
                faults.append(c)
            if due is None and lasttx and (not tx):
                due = c + 217
                slot = 0
                acc = 0
                start = c
            if c == due:
                if slot == 0 and tx:
                    errors.append(['start', c])
                elif slot == 9:
                    if not tx:
                        errors.append(['stop', c])
                    uart.append(acc)
                    uf.append([start, c])
                    due = None
                elif slot > 0:
                    acc |= tx << slot - 1
                if due is not None:
                    slot += 1
                    due += 435
            if lastcs and (not cs):
                frame = {'start': c, 'edges': [], 'samples': [], 'bits': 0, 'value': 0}
            if frame is not None and clk != lastclk:
                frame['edges'].append(c)
                if clk:
                    frame['samples'].append(c)
                    frame['bits'] += 1
                    frame['value'] = frame['value'] << 1 | mosi
            if not lastcs and cs:
                if frame is None:
                    errors.append(['CS', c])
                else:
                    frame['end'] = c
                    frames.append(frame)
                    frame = None
            lastcs = cs
            lastclk = clk
            lasttx = tx
        idx = 0
        checked = 0
        badlevels = []
        for c, tx, cs, clk in rows:
            while idx < len(uf) and c >= uf[idx][0] + 4350:
                idx += 1
            if idx < len(uf) and uf[idx][0] <= c < uf[idx][0] + 4350 and (idx < len(case['expected_reply'])):
                bit = (c - uf[idx][0]) // 435
                b = case['expected_reply'][idx]
                want = 0 if bit == 0 else 1 if bit == 9 else b >> bit - 1 & 1
                checked += 1
                if tx != want:
                    badlevels.append(c)
        validated = marks.get('VALIDATED', [None])[0]
        validstart = marks['VALID_START'][0]
        validend = marks['VALID_END'][0]
        stopstart = validstart + 5 * 4350 + 9 * 435
        profile = []
        for f in frames:
            e = f['edges']
            profile.append({'value': f['value'], 'bits': f['bits'], 'edges': len(e), 'setup': e[0] - f['start'] if e else None, 'hold': f['end'] - e[-1] if e else None, 'deltas': sorted(set((b - a for a, b in zip(e, e[1:]))))})
        overlap = sum((any((a <= s < b for a, b in uf)) for f in frames for s in f['samples']))
        early = sum((b < frames[-1]['end'] for a, b in uf)) if frames else 0
        crcok = len(uart) == 6 and binascii.crc_hqx(bytes(uart[1:4]), 65535) == uart[4] << 8 | uart[5]
        malformedquiet = all((tx == 1 and cs == 1 and (clk == 0) for c, tx, cs, clk in rows if marks['BAD_START'][0] <= c < validstart))
        checks = {'uart_exact': uart == case['expected_reply'], 'uart_crc': crcok, 'uart_bit_timing': checked == 26100 and (not badlevels), 'single_SPI_payload': len(frames) == 1 and frames[0]['value'] == case['payload'], 'spi_rx_loopback': [x['byte'] for x in rx] == [case['payload']], 'SPI_framing': len(frames) == 1 and profile[0]['bits'] == 8 and (profile[0]['edges'] == 16) and (frame is None), 'SPI_period': len(frames) == 1 and profile[0]['deltas'] == [1280], 'CS_setup_hold': len(frames) == 1 and profile[0]['setup'] == 1280 and (profile[0]['hold'] == 0), 'malformed_no_UART_SPI': malformedquiet, 'single_validated_entry': len(marks.get('VALIDATED', [])) == 1, 'causal_after_validation': validated is not None and validated >= stopstart and all((f['start'] >= validated for f in frames)) and all((a >= validated for a, b in uf)), 'overlap': overlap > 0 and early > 0, 'no_fault': not faults, 'no_oracle_errors': not errors, 'idle10000': validstart - marks['BAD_END'][0] == 10000, 'fixed_drain': marks['END'][0] - validend == 60000}
        shift = uf[-1][1] + 1 - frames[0]['start'] if uf and frames else 0
        translated = sum((any((a <= s + shift < b for a, b in uf)) for f in frames for s in f['samples'])) if shift else None
        wrong = case['expected_reply'].copy()
        wrong[3] ^= 1
        negatives = {'wrong_UART_payload_rejected': uart != wrong, 'wrong_SPI_payload_rejected': bool(frames) and frames[0]['value'] != case['payload'] ^ 1, 'translated_SPI_overlap': translated, 'translated_nonoverlap_rejected': translated == 0}
        timing = {'START_to_ACK': marks['ACK'][0] - marks['START'][0], 'validation_from_valid_ingress': validated - validstart if validated else None, 'SPI_CS_from_validation': frames[0]['start'] - validated if frames and validated else None, 'first_UART_from_validation': uf[0][0] - validated if uf and validated else None, 'SPI_end_from_valid_end': frames[-1]['end'] - validend if frames else None, 'UART_last_stop_sample_from_valid_end': uf[-1][1] - validend if uf else None, 'UART_full_stop_end_from_valid_end': uf[-1][0] + 4350 - validend if uf else None, 'deadline_from_valid_end': marks['END'][0] - validend}
        if arm == 'reply_only':
            for key in ['single_SPI_payload', 'spi_rx_loopback', 'SPI_framing', 'SPI_period', 'CS_setup_hold', 'overlap']:
                checks.pop(key)
            checks['SPI_idle_whole_measured_run'] = not frames and frame is None and all((cs == 1 and clk == 0 for c, tx, cs, clk in rows))
            checks['no_SPI_RX_completion'] = not rx
            negatives = {'wrong_UART_payload_rejected': uart != wrong}
        r = {'arm': arm, 'seed': case['seed'], 'payload': case['payload'], 'status': 'PASS' if all(checks.values()) and all((v for k, v in negatives.items() if k != 'translated_SPI_overlap')) else 'FAIL', 'checks': checks, 'marks': marks, 'timing_cycles': timing, 'uart': uart, 'spi_tx': [f['value'] for f in frames], 'spi_rx': rx, 'overlap_sampling_edges': overlap, 'UART_bytes_before_SPI_drain': early, 'profile': profile, 'negative_controls': negatives, 'errors': errors, 'UART_full_bit_ticks_checked': checked, 'remaining_SPI_frame': frame}
        (d / 'events.json').write_text(json.dumps({'uart_frames': uf, 'spi_frames': frames}, indent=2))
        results.append(r)
    assert results[0]['uart'] == results[1]['uart']
    assert results[0]['timing_cycles']['START_to_ACK'] == results[1]['timing_cycles']['START_to_ACK'] == 338
    for key in ['BAD_START', 'BAD_END', 'VALID_START', 'VALID_END', 'END']:
        assert results[0]['marks'][key][0] - results[0]['marks']['START'][0] == results[1]['marks'][key][0] - results[1]['marks']['START'][0]
    (p / 'result.json').write_text(json.dumps(results, indent=2))
    return results
