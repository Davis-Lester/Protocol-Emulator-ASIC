"""Run the Tiny Tapeout pin tests and pulse scoreboard using Questa in batch mode."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "test"))
from pulse_reference import compare, prepare


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bin", type=Path, help="Questa executable directory (otherwise use PATH)")
    parser.add_argument("--shard", type=int, choices=[*range(11),*range(20,26),*range(30,38)],
                        help="Run one gate-interface shard against behavioral RTL (not gate-level verification)")
    parser.add_argument("--compare-reference", action="store_true", help="Compare engine pins with frozen full top in mode zero")
    parser.add_argument('--queued-gl', type=Path, metavar='NETLIST')
    parser.add_argument('--models', type=Path, help='CMOS5L simulation models')
    args = parser.parse_args()
    if bool(args.queued_gl) != bool(args.models):
        parser.error('specify both --queued-gl and --models')
    runs = ROOT / "runs"
    runs.mkdir(exist_ok=True)
    directory = Path(tempfile.mkdtemp(prefix="questa-engine-", dir=runs))
    print(f"Run directory: {directory}", flush=True)
    rtl = [ROOT / "src" / name for name in (
        "protocol_emulator.v", "protocol_spi.v", "protocol_core.v", "autonomous_tx.v", "queued_transfer.v", "timed_rx.v",
    )]
    if args.queued_gl:
        rtl = [(args.models / ('sg13cmos5l_' + suffix + '.v')).resolve()
               for suffix in ['udp', 'stdcell']] + [args.queued_gl.resolve()]
    inputs = rtl + [ROOT / name for name in ("test/tb.v", "test/engine_checks.vh",
                    "test/pulse_reference.py", "programs/pulse.asm", "programs/uart_tx.asm",
                    "programs/uart_fifo_tx.asm", "programs/uart_rx.asm", "programs/autonomous_uart_reply.asm", "model/engine.py",
                    "tools/assembler.py", "scripts/questa_engine.py", "test/spi_controller_checks.vh")]
    inputs.extend(ROOT / name for name in ("experiments/variable_packet/byte_spi_tb.sv",
                  "experiments/autonomous_tx/tx_spi_tb.sv", "experiments/autonomous_tx/crc16_reply.asm"))
    inputs.extend(ROOT / "programs" / f"spi_mode{mode}.asm" for mode in range(4))
    inputs.extend(ROOT / path for path in ("programs/i2c.asm.in", "programs/i2c_receive.asm.in", "tools/i2c.py",
                                            "programs/serial_command_reply.asm", "test/packed_serial_checks.vh", "tools/isa_v2.py",
                                            "test/timed_rx_checks.vh",
                                            "test/i2c_controller_checks.vh", "programs/jtag.asm",
                                            "tools/jtag.py", "test/jtag_controller_checks.vh",
                                            "programs/ps2_rx.asm", "programs/ps2_echo.asm.in", "tools/ps2.py",
                                            "test/ps2_keyboard_checks.vh", "programs/swd_dpidr.asm",
                                            "programs/swj_select.asm.in", "tools/swd.py", "test/swd_host_checks.vh",
                                            "test/usb_hid_checks.vh", "test/rmii_checks.vh", "fpga/kv260/usb_vectors.py",
                                            "model/usb_hid_control.py", "model/usb_low_speed.py",
                                            "verification/test_usb_hid_control.py", "verification/test_usb_low_speed.py"))
    record = {"commit": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(),
              "git_status": subprocess.check_output(["git", "status", "--short"], cwd=ROOT, text=True),
              "input_sha256": {(str(p) if args.queued_gl else p.relative_to(ROOT).as_posix()): hashlib.sha256(p.read_bytes()).hexdigest()
                               for p in inputs},
              "pdk": "RTL behavioral simulation", "commands": [], "result": "FAIL"}

    def run(tool, arguments, log_name):
        binary = tool + (".exe" if os.name == "nt" else "")
        path = str(args.bin.resolve() / binary) if args.bin else shutil.which(binary)
        if not path:
            raise RuntimeError(f"{binary} missing from PATH; specify --bin")
        cmd = [path, *map(str, arguments)]
        entry = {"argv": cmd, "log": log_name, "exit_code": None}
        record["commands"].append(entry)
        result = subprocess.run(cmd, cwd=directory, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                text=True, errors="replace")
        entry["exit_code"] = result.returncode
        (directory / log_name).write_text(result.stdout, encoding="utf-8")
        if result.returncode:
            raise RuntimeError(f"{tool} exited {result.returncode}\n{result.stdout[-2500:]}")
        return result.stdout

    try:
        build = directory / "sim_build"
        if args.compare_reference:
            baseline=subprocess.check_output(["git","show","e907eeb:src/protocol_emulator.v"],cwd=ROOT).decode().replace("module tt_um_davis_lester_protocol_emulator", "module reference_full_top",1)
            (directory/"reference_top.v").write_text(baseline,encoding="utf-8")
            rtl.extend(ROOT/"src"/n for n in ("usb_hid_device.v","usb_ls_device.v","usb_ls_rx.v","usb_ls_tx.v","usb_report_spi.v","rmii_mac.v","rmii_packet_spi.v"))
            rtl.append(directory/"reference_top.v")
        expected = prepare(build)
        if args.shard is not None and 12 <= args.shard <= 16:
            groups=[]
            for line in (build / "usb_hid_trace.txt").read_text().splitlines(True):
                if int(line.split()[0],16) & (1<<24): groups.append([])
                groups[-1].append(line)
            assert len(groups)==5
            (build / "usb_hid_trace.txt").write_text("".join(groups[args.shard-12]))
        record["shard"] = args.shard
        definitions = [] if args.shard is None else ["+define+GL_TEST",f"+define+GL_SHARD={args.shard}"]
        if args.queued_gl:
            if args.shard is None or args.compare_reference:
                raise ValueError('queued GL requires a shard without RTL reference')
            definitions.extend(['+define+QUEUED_GL', '+define+FUNCTIONAL', '+define+SIM'])
            record["pdk"] = "CMOS5L functional gate simulation"
        for tool in ("vlog", "vsim"):
            record[tool] = run(tool, ["-version"], tool + "-version.log").strip()
        run("vlib", ["work"], "vlib.log")
        run("vlog", ["-sv", "+define+QUESTA_STANDALONE", *(["+define+ENGINE_ONLY_EQUIV"] if args.compare_reference else []), *definitions, "+incdir+" + str(ROOT / "test"), "+incdir+" + str(ROOT / "experiments/variable_packet"), "+incdir+" + str(ROOT / "experiments/autonomous_tx"),
                     *rtl, ROOT / "test/tb.v"], "compile.log")
        output = run("vsim", ["-c", "-onfinish", "stop", "work.tb", "-do",
                     "onerror {quit -code 1}; run 240 ms; quit -code 0"], "simulate.log")
        marker = "ENGINE PIN CHECKS PASSED" if args.shard is None else f"GL SHARD {args.shard} PASSED"
        if marker not in output or "ENGINE FAIL:" in output or "** Fatal" in output or "** Error" in output:
            raise RuntimeError(f"Pin checks did not pass. See {directory / 'simulate.log'}")
        if args.compare_reference and "PASS frozen full-top engine reference:" not in output:
            raise RuntimeError("Missing frozen reference comparison")
        if args.shard is None:
            if "1055 checked reply bytes" not in output or "383 checked reply bytes" not in output:
                raise RuntimeError("Missing legacy/autonomous CRC16 independent reply checks")
            compare(build, expected)
        elif args.shard == 0: compare(build, expected, ("pulse","uart","fifo"))
        elif args.shard == 3: compare(build, expected, ("jtag",))
        elif args.shard == 6: compare(build, expected, ("swd",))
        record["result"] = "PASS"
        if args.queued_gl:
            print(f"PASS: queued gate shard {args.shard}")
        else:
            print("PASS: full RTL pin regression" if args.shard is None else f"PASS: behavioral RTL gate-interface shard {args.shard}")
    except (OSError, RuntimeError, ValueError, AssertionError) as exc:
        record["error"] = str(exc)
        print(f"FAIL: {exc}", file=sys.stderr)
    finally:
        (directory / "result.json").write_text(json.dumps(record, indent=2), encoding="utf-8")
    return int(record["result"] != "PASS")


if __name__ == "__main__":
    sys.exit(main())
