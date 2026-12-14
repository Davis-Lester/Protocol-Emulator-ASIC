import unittest

from tools.assembler import AssemblyError, assemble, disassemble
from tools.serial_host import load
from tools.timed_rx_host import set_owner, status


class AutonomousInterfaceTests(unittest.TestCase):
    def test_instruction_round_trip_and_bounds(self):
        for timeout in (0, 1, 174, 4096, 65535):
            words = assemble(f"GET_TIMED_RX {timeout}\nMOV_RX_TX\nHALT", isa=2)
            self.assertEqual(words, [0xE00002 | timeout << 4, 0xE00006, 0])
            self.assertEqual(assemble(disassemble(words, isa=2), isa=2), words)
        for text in ("GET_TIMED_RX -1", "GET_TIMED_RX 65536", "MOV_RX_TX 1"):
            with self.assertRaises(AssemblyError):
                assemble(text, isa=2)
        with self.assertRaises(AssemblyError):
            assemble("GET_TIMED_RX 0", isa=1)

    def test_loader_checks_capability_before_stopping(self):
        requests = []
        def old_device(frame):
            requests.append(frame)
            return b"\x00\x00\x00\x02\x01\x01"
        with self.assertRaisesRegex(OSError, "Autonomous"):
            load(old_device, assemble("GET_TIMED_RX 0", isa=2),
                 half_period=10, fifo_timeout=64)
        self.assertEqual(len(requests), 1)
        self.assertEqual(requests[0][:2], b"\x0c\x00")

    def test_owner_wire_encoding_and_status(self):
        def exchange(frame):
            if frame[:2] == b"\x11\x01":
                self.assertEqual(frame[2], 1)
                return bytes(5)
            self.assertEqual(frame[:2], b"\x0f\x00")
            return bytes.fromhex("0000000126")
        set_owner(exchange, engine=True)
        state = status(exchange)
        self.assertEqual(state.count, 2)
        self.assertTrue(state.enabled and state.engine_owner)
        self.assertFalse(state.overrun or state.framing_error)


if __name__ == "__main__":
    unittest.main()
