import json
from pathlib import Path
import subprocess
import sys
import unittest


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "skills/jlc-spec-guard/scripts/verify.py"
FIXTURES = ROOT / "examples/stc8h"


class VerificationScenarios(unittest.TestCase):
    def check_case(self, name, exit_code, findings, actual_nets):
        result = subprocess.run(
            [sys.executable, str(SCRIPT), str(FIXTURES / "hardware-spec.json"),
             str(FIXTURES / f"{name}.json")],
            capture_output=True,
            text=True,
            encoding="utf-8",
        )
        self.assertEqual(result.returncode, exit_code, result.stderr)
        report = json.loads(result.stdout)
        self.assertEqual(report["passed"], exit_code == 0)
        self.assertEqual([check["id"] for check in report["checks"]], ["PWR-01", "PWR-02"])
        self.assertEqual([check["findings"] for check in report["checks"]], [findings] * 2)
        self.assertEqual(
            [(check["schematic"], check["pcb"]) for check in report["checks"]],
            actual_nets,
        )

    def test_correct_connections(self):
        self.check_case("pass", 0, [], [("+5V", "+5V"), ("GND", "GND")])

    def test_polarity_reversed(self):
        self.check_case("reversed", 1, ["contract_mismatch"], [("GND", "GND"), ("+5V", "+5V")])

    def test_pcb_keeps_old_nets(self):
        self.check_case("stale-pcb", 1, ["pcb_mismatch"], [("+5V", "GND"), ("GND", "+5V")])
