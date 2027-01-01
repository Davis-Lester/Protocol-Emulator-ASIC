"""Exercise simulator selection without requiring an HDL installation."""
import os
import unittest
from unittest.mock import Mock, patch

from experiments.simulator import Simulator


class SimulatorTest(unittest.TestCase):
    @patch.dict(os.environ, {}, clear=True)
    def test_open_default_and_runtime_diagnostics(self):
        for diagnostic in ("ERROR", "FATAL", "WARNING"):
            with self.subTest(diagnostic=diagnostic):
                run = Mock(side_effect=["compiler", "runtime", "", f"PASS\n{diagnostic}: bench.sv"])
                report = {}
                sim = Simulator(run, report, "top", ["cells.v", "bench.sv"], functional=True)
                self.assertEqual(report["simulator"], "icarus")
                run.assert_called_with("compile", "iverilog", "-g2012", "-s", "top",
                                       "-o", "bench.vvp", "-DSIM", "-DFUNCTIONAL",
                                       "cells.v", "bench.sv")
                with self.assertRaises(RuntimeError):
                    sim.simulate()
                run.assert_called_with("sim", "vvp", "bench.vvp")

    @patch.dict(os.environ, PE_SIM="icarus")
    def test_unusable_cell_model(self):
        run = Mock(side_effect=["compiler", "runtime", "warning: signal left undriven"])
        with self.assertRaises(RuntimeError):
            Simulator(run, {}, "top", ["bench.sv"])

    @patch.dict(os.environ, PE_SIM="unknown")
    def test_no_silent_fallback(self):
        run = Mock()
        with self.assertRaises(ValueError):
            Simulator(run, {}, "top", [])
        run.assert_not_called()

    @patch.dict(os.environ, PE_SIM="questa")
    def test_optional_questa(self):
        clean = "Errors: 0, Warnings: 0"
        run = Mock(side_effect=["version", "", clean, clean])
        sim = Simulator(run, {}, "top", ["bench.sv"])
        self.assertEqual(sim.simulate(), clean)
        self.assertEqual([call.args[1] for call in run.call_args_list],
                         ["vsim", "vlib", "vlog", "vsim"])
