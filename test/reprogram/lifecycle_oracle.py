"""Independent saved-pin checks for the one-byte stop/reprogram regression."""
from pathlib import Path
import json

def check(directory):
    p = Path(directory)
    r = {x['arm']: x for x in json.loads((p / 'result.json').read_text())}
    marks = {}
    hosts = []
    rows = []
    for line in (p / 'audit.txt').read_text().splitlines():
        s = line.split()
        if s[0] == 'P':
            rows.append((int(s[1]), *[int(x, 16) for x in s[2:6]], int(s[6]), int(s[7])))
        elif s[0] == 'HOST':
            hosts.append({'cycle': int(s[1]), 'op': int(s[2], 16), 'response': s[3]})
        else:
            marks.setdefault(s[0], []).append(int(s[1]))
    begin = marks['SWAP_BEGIN'][0]
    end = marks['SWAP_END'][0]
    stop = marks['STOP_ACCEPT'][0]
    restart = marks['START'][1]
    checked = marks['STOP_CHECKED'][0]
    ack1 = r['reply_only']['marks']['ACK'][0]
    valid2 = r['forward']['marks']['VALID_START'][0]
    quietrows = [x for x in rows if begin <= x[0] < valid2]
    badquiet = []
    badhost = []
    badreset = []
    badrelease = []
    hostedges = 0
    emuedges = 0
    oldhost = 0
    oldemu = 0
    for c, ui, v, oe, st, rst, ena in rows:
        tx = v >> 1 & 1 if oe & 2 else 1
        cs = v >> 6 & 1 if oe & 64 else 1
        clk = v >> 3 & 1 if oe & 8 else 0
        if not rst or not ena:
            badreset.append(c)
        if begin <= c < valid2 and (tx != 1 or cs != 1 or clk != 0):
            badquiet.append(c)
        if ack1 < c < begin or c > end:
            if ui & 7 != 4:
                badhost.append(c)
        if checked <= c < restart and oe != 0:
            badrelease.append(c)
        if begin <= c <= end:
            hostedges += int(ui & 1 != oldhost)
            emuedges += int(clk != oldemu)
        oldhost = ui & 1
        oldemu = clk
    assert not (badquiet or badhost or badreset or badrelease)
    assert all((h['cycle'] <= ack1 or begin <= h['cycle'] <= end for h in hosts))
    swaphost = [h for h in hosts if begin <= h['cycle'] <= end]
    ops = [h['op'] for h in swaphost]
    assert ops == [1, 2] + [3] * 47 + [4, 17, 14, 6]
    assert all((int(h['response'], 16) == 0 for h in swaphost))
    assert marks['DRAINED'] == [begin, checked, r['forward']['marks']['END'][0]]
    a = {'status': 'PASS', 'markers': marks, 'reset_select_samples_checked': len(rows), 'quiet_samples_between_phase1_end_and_phase2_valid_input': len(quietrows), 'swap_commands': swaphost, 'swap_host_clock_edges': hostedges, 'swap_emulator_SPI_edges': emuedges, 'checks': {'no_reset_deselect': not badreset, 'no_stale_UART_SPI': not badquiet, 'host_only_allowed_windows': not badhost, 'stopped_outputs_released': not badrelease, 'all_swap_command_responses_OK': True, 'drain_assertions_passed': True}, 'downtime_cycles': {'STOP_accept_to_START_accept': restart - stop, 'STOP_accept_to_second_ingress': end - stop, 'swap_interval': end - begin, 'first_phase_end_to_second_ingress': end - begin}, 'downtime_us': {'STOP_accept_to_START_accept': (restart - stop) * 0.02, 'STOP_accept_to_second_ingress': (end - stop) * 0.02, 'swap_interval': (end - begin) * 0.02}}
    (p / 'audit-result.json').write_text(json.dumps(a, indent=2))
    return a
