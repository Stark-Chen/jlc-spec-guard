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

    def run_typec_case(self, name):
        fixtures = FIXTURES.parent / "typec-light"
        result = subprocess.run(
            [sys.executable, str(SCRIPT), str(fixtures / "hardware-spec.json"),
             str(fixtures / f"{name}.json")],
            capture_output=True,
            text=True,
            encoding="utf-8",
        )
        self.assertEqual(result.returncode, 1, result.stderr)
        report = json.loads(result.stdout)
        self.assertEqual(report["scope"], "connectivity_constraints")
        return report["checks"]

    def test_typec_endpoint_mapping_with_different_net_names(self):
        cc1, cc2, separate = self.run_typec_case("stale-pcb")
        self.assertEqual((cc1["id"], cc1["findings"]), ("CC1", []))
        self.assertEqual(cc1["pcb"][0]["pin"], "A5")
        self.assertEqual((cc2["id"], cc2["findings"]), ("CC2", ["pcb_mismatch"]))
        self.assertEqual(cc2["pcb"][0]["pin"], "B5")
        self.assertEqual(separate["findings"], [])

    def test_typec_cc_lines_joined_on_pcb(self):
        cc1, cc2, separate = self.run_typec_case("joined-cc")
        self.assertEqual(cc1["findings"], [])
        self.assertEqual(cc2["findings"], [])
        self.assertEqual((separate["id"], separate["findings"]), ("CC-SEPARATE", ["pcb_mismatch"]))
