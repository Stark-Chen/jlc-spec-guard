"""Offline regression checks. Run with python -m unittest discover -s tests."""
import copy
import json
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "skills" / "jlc-spec-guard" / "scripts"))

from budget import battery, power, recording, resources
from oshwhub import VisiblePage, project_url
from project_context import inspect_project
from validate_spec import read_spec, validate


class Budgets(unittest.TestCase):
    def test_ideal_limit(self):
        result = power(5, 1, 12, 1)
        self.assertEqual(result["status"], "impossible_even_ideal")
        self.assertEqual(result["margin_w"], -7)
        self.assertEqual(power(5, 1, 5, 1)["status"], "no_margin")
        self.assertEqual(power(5, 1, 4.5, 1, .8)["status"], "exceeds_estimate")

    def test_runtime(self):
        result = battery(2000, 365, 100, 3, 60, 0)
        self.assertAlmostEqual(result["budget_ratio"], 21.9)
        self.assertAlmostEqual(result["estimated_days"], 2000 / 120)
        self.assertFalse(result["meets_estimate"])
        self.assertEqual(battery(24, 1, 1, 0, 60, 1)["estimated_days"], 1)

    def test_resource_shortfall(self):
        self.assertEqual(resources(8, 5, 4)["shortfall"], 1)

    def test_recording(self):
        result = recording(1000, 2, 24, 16)
        self.assertEqual(result["required_mb"], 172.8)
        self.assertFalse(result["fits_raw_data"])

    def test_bad_inputs(self):
        with self.assertRaises(ValueError):
            power(5, 1, 12, 1, 1.2)
        with self.assertRaises(ValueError):
            battery(2000, 100, 1, 5, 4, 1)
        with self.assertRaises(ValueError):
            resources(5, 6, 1)


class Contracts(unittest.TestCase):
    def setUp(self):
        self.doc = read_spec(ROOT / "examples" / "nightlight.json")

    def test_partial_coverage(self):
        self.assertEqual(validate(self.doc)["unresolved_intents"], ["边充边亮"])
        self.doc["open_questions"].clear()
        with self.assertRaisesRegex(ValueError, "原始意图"):
            validate(self.doc)

    def test_wrong_status(self):
        self.doc["status"] = "ready"
        with self.assertRaisesRegex(ValueError, "draft"):
            validate(self.doc)

    def test_each_entry_has_an_intent(self):
        for field in ("requirements", "open_questions"):
            doc = copy.deepcopy(self.doc)
            doc[field][0]["covers"] = []
            with self.subTest(field=field), self.assertRaisesRegex(ValueError, "covers"):
                validate(doc)

    def test_conflict(self):
        self.doc["open_questions"][0]["kind"] = "conflict"
        self.doc["status"] = "conflict"
        self.assertEqual(validate(self.doc)["status"], "conflict")
        self.doc["open_questions"][0]["blocking"] = False
        with self.assertRaisesRegex(ValueError, "必须阻塞"):
            validate(self.doc)

    def test_types_and_sources(self):
        for field, value in (("basis", "proposal"), ("source", "  "), ("acceptance", None),
                             ("depends_on", ["nonexistent"]), ("id", "PWR-01")):
            with self.subTest(field=field), self.assertRaises(ValueError):
                doc = copy.deepcopy(self.doc)
                doc["requirements"][0][field] = value
                validate(doc)

    def test_ready(self):
        self.doc["status"] = "ready"
        self.doc["intents"].remove("边充边亮")
        self.doc["open_questions"].clear()
        self.assertEqual(validate(self.doc)["status"], "ready")

    def test_blocker_must_have_a_resolution(self):
        old = copy.deepcopy(self.doc)
        question = self.doc["open_questions"].pop()["question"]
        self.doc["intents"].remove("边充边亮")
        self.doc.update(retired_intents=["边充边亮"], status="ready")
        with self.assertRaisesRegex(ValueError, "关闭依据"):
            validate(self.doc, old)
        self.doc["resolved"] = [{"question": question, "reason": "用户已明确取消边充边亮"}]
        validate(self.doc, old)

    def test_change_chain(self):
        self.doc["requirements"].append(dict(self.doc["requirements"][1],
                                             id="PWR-02", depends_on=["PWR-01"]))
        old = copy.deepcopy(self.doc)
        self.doc["requirements"][0].update(requirement="允许另一种输入", acceptance="新条件")
        with self.assertRaisesRegex(ValueError, "PWR-02"):
            validate(self.doc, old)
        self.doc["reviewed"] = [{"id": item["id"], "reason": "切换体验仍适用"}
                                for item in self.doc["requirements"][1:]]
        validate(self.doc, old)

    def test_legacy_and_retirement(self):
        old = copy.deepcopy(self.doc)
        del old["version"]
        with self.assertRaisesRegex(ValueError, "旧版"):
            validate(old)
        validate(self.doc, old)
        self.doc["requirements"].pop()
        self.doc["intents"].remove("拔线继续亮")
        with self.assertRaisesRegex(ValueError, "旧编号"):
            validate(self.doc, old)
        self.doc.update(retired_ids=["PWR-01"], retired_intents=["拔线继续亮"])
        validate(self.doc, old)


class Projects(unittest.TestCase):
    def test_bad_index(self):
        with tempfile.TemporaryDirectory() as temp:
            index = Path(temp) / "board.eprj3"
            for profile in (None, [], {"sheets": [], "schematics": {}}):
                index.write_text(json.dumps({"format": "folder", "profile": profile}))
                with self.assertRaisesRegex(ValueError, "工程索引"):
                    inspect_project(index)

    def test_only_live_sheet_objects(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            index = root / "board.eprj3"
            profile = {"schematics": {"s": {"name": "main"}},
                       "sheets": {"a": {"title": "P1", "schematic_uuid": "s"}}}
            index.write_text(json.dumps({"format": "folder", "profile": profile}))
            issues = inspect_project(index)["issues"]
            self.assertTrue(issues)
            self.assertNotIn(str(root), " ".join(issues))
            page = root / "sch" / "main" / "P1.esch2"
            page.parent.mkdir(parents=True)
            page.write_text('\n'.join([
                '{"type":"DOCHEAD"}||{"docType":"SYMBOL"}|',
                '{"type":"COMPONENT","id":"unused"}||{}|',
                '{"type":"DOCHEAD"}||{"docType":"SCH_PAGE","uuid":"a"}|',
                '{"type":"COMPONENT","id":"a"}||{"partId":"sensor"}|',
                '{"type":"ATTR","id":"d"}||{"key":"Designator","parentId":"a","value":"U1"}|',
                '{"type":"WIRE","id":"w"}||{}|',
                '{"type":"ATTR","id":"n"}||{"key":"NET","parentId":"w","value":"OLD"}|',
                '{"type":"ATTR","id":"n"}|||',
                '{"type":"ATTR","id":"x"}||{"key":"NET","parentId":"w","value":"SCL"}',
            ]))
            before = page.read_bytes()
            result = inspect_project(index)
            self.assertFalse(result["issues"])
            self.assertEqual(result["pages"][0]["labels"], ["SCL"])
            self.assertEqual(result["pages"][0]["components"][0]["ref"], "U1")
            self.assertEqual(page.read_bytes(), before)
            page.write_text('{"type":"DOCHEAD"}||{"docType":"SCH_PAGE","uuid":"other"}|')
            self.assertTrue(inspect_project(index)["issues"])

    def test_public_candidates(self):
        page = VisiblePage()
        page.feed('<script>private</script><a href="/demo/light?tracking=1">灯</a>')
        self.assertEqual(page.links, {"https://oshwhub.com/demo/light": "灯"})
        self.assertEqual(page.text, ["灯"])
        self.assertIsNone(project_url("https://example.com/demo/light"))
        self.assertIsNone(project_url("https://oshwhub.com/article/a"))


if __name__ == "__main__":
    unittest.main()
