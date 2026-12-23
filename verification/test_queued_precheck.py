"""Exercise the artifact-only CLI up to the Docker boundary, without EDA tools."""
import json
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

RECIPE = Path(__file__).resolve().parents[1] / "scripts/queued"


class PrecheckCLI(unittest.TestCase):
    def test_downloaded_submission(self):
        top = json.loads((RECIPE / "config.json").read_text())["DESIGN_NAME"]
        entry = RECIPE / "precheck.py"
        with tempfile.TemporaryDirectory() as tmp, patch.object(sys, "path", [str(RECIPE), *sys.path]):
            from verify import EXPECTED
            sub = Path(tmp).resolve() / "submission"
            sub.mkdir()
            with (patch.object(sys, "argv", [str(entry), tmp, tmp]),
                  patch("subprocess.check_output", return_value="a329b99ef7e38e8c7953c06e2a02fb94bf67dbdd"),
                  patch("build.digest", side_effect=lambda p: {".v": EXPECTED["nl"],
                        ".lef": EXPECTED["lef"], ".yaml": "info"}[p.suffix]),
                  patch("verify.stream_identity", return_value=EXPECTED["normalized_gds"]),
                  patch("build.pdk_mount", return_value="fixture:/pdk:ro"),
                  patch("subprocess.run", side_effect=[subprocess.CompletedProcess([], 0),
                                                       RuntimeError("Docker intercepted")]) as run):
                with self.assertRaisesRegex(RuntimeError, "Docker intercepted"):
                    runpy.run_path(str(entry), run_name="__main__")
            cmd = run.call_args.args[0]
            self.assertEqual(cmd[:2], ["docker", "run"])
            self.assertIn(f"{sub}:/submission:ro", cmd)
            self.assertIn(f"topcell={top} ", cmd[-1])
            self.assertTrue(cmd[-1].endswith(f"--gds /submission/{top}.gds --tech ihp-sg13cmos5l"))
