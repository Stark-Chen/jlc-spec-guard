"""Offline transfer tests, including CLI failures and same-name windows."""
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "skills" / "jlc-spec-guard" / "scripts"))

import handoff


class Transfer(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.spec = self.root / "hardware-spec.json"
        self.packet = self.root / handoff.PACKET
        self.board = self.root / "demo.eprj3"
        self.board.write_text("{}", encoding="utf-8")
        self.doc = dict(version=2, goal="测试灯", status="ready", intents=["点亮"],
                        requirements=[dict(id="L1", requirement="供电时灯亮", source="确认",
                                           basis="confirmed", acceptance="上电观察灯亮",
                                           covers=["点亮"])], open_questions=[], handoff="仅预检")
        self.save()
        which = patch("handoff.shutil.which", return_value="lceda-pro")
        which.start()
        self.addCleanup(which.stop)
        self.doctor = dict(connected=True, resultChannel=True, versionMatch=True)

    def save(self):
        self.spec.write_text(json.dumps(self.doc), encoding="utf-8")

    def issue(self, new=False):
        return handoff.prepare(self.spec, self.board, new, "review", True)

    def test_confirmation(self):
        with self.assertRaises(ValueError):
            handoff.prepare(self.spec, self.board, False, "both", False)
        self.assertFalse(self.packet.exists())

    def test_draft_and_conflict(self):
        for state, kind in (("draft", "missing"), ("conflict", "conflict")):
            self.doc.update(status=state, open_questions=[dict(
                question="亮度？", affects="功率", kind=kind, blocking=True, covers=["点亮"])])
            self.save()
            with self.assertRaises(ValueError):
                self.issue()
            self.assertFalse(self.packet.exists())

    def test_changed_requirements(self):
        self.issue()
        self.doc["goal"] = "变更后的目标"
        self.save()
        with patch("handoff.probe") as probe, self.assertRaisesRegex(ValueError, "失效"):
            handoff.receive(self.packet)
        probe.assert_not_called()

    def test_exact_target_only(self):
        self.issue()
        self.assertNotIn("测试灯", self.packet.read_text(encoding="utf-8"))
        entries = [dict(status="alive", path=str(self.root / "other" / self.board.name),
                        sessionId="other"), dict(status="closed", path=str(self.board), sessionId="old"),
                   dict(status="alive", path=None, sessionId="empty"),
                   dict(status="alive", path=str(self.board), sessionId="ours")]
        with patch("handoff.query", side_effect=[self.doctor, entries]) as query:
            result = handoff.receive(self.packet)
        self.assertEqual([c.args[1:] for c in query.call_args_list], [("doctor",), ("session", "list")])
        self.assertEqual(result["connection"]["session"], "ours")
        self.assertEqual(result["scope"], "review")
        self.assertEqual(result["spec"], self.doc)

    def test_ambiguous(self):
        self.issue()
        entries = [dict(status="alive", path=str(self.board), sessionId=i) for i in ("a", "b")]
        with patch("handoff.query", side_effect=[self.doctor, entries]), self.assertRaises(ValueError):
            handoff.receive(self.packet)

    def test_no_session(self):
        self.issue()
        with patch("handoff.query", side_effect=[self.doctor, []]):
            self.assertEqual(handoff.receive(self.packet)["connection"]["target_state"], "not_open")

    def test_new_target(self):
        with self.assertRaises(ValueError):
            self.issue(new=True)
        self.board = self.root / "new.eprj3"
        self.issue(new=True)
        with patch("handoff.query", side_effect=[self.doctor, []]):
            self.assertEqual(handoff.receive(self.packet)["connection"]["target_state"], "not_created")
        self.assertFalse(self.board.exists())
        self.board.touch()
        with self.assertRaises(ValueError):
            handoff.receive(self.packet)

    def test_offline(self):
        self.issue()
        with patch("handoff.query", return_value=dict(connected=False)), self.assertRaises(ValueError):
            handoff.receive(self.packet)
        self.assertTrue(self.packet.exists())


if __name__ == "__main__":
    unittest.main()
