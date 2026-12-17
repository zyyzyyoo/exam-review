"""End-to-end tests using only synthetic data and the Python standard library."""
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "skills/exam-review/scripts/review.py"
DEMO = ROOT / "examples/demo.py"


class ReviewTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name) / "试用 vault"
        subprocess.run([sys.executable, DEMO, self.root], check=True, capture_output=True)
        self.course = self.root / "数据小课"
        self.log = self.course / "学习记录/作答.jsonl"
        self.report = self.course / "学习记录/数据小课进度.md"

    def cli(self, action, *args, error=None):
        r = subprocess.run([sys.executable, SCRIPT, action, self.course, *args],
                           capture_output=True, encoding="utf-8")
        if error:
            self.assertNotEqual(r.returncode, 0)
            self.assertIn(error, r.stderr + r.stdout)
        else:
            self.assertEqual(r.returncode, 0, r.stderr)
        return r.stdout

    def record(self, name, action, *args, chapter="第1章", rnd=1, **kw):
        return self.cli("record", name, action, "--chapter", chapter, "--round", str(rnd),
                        "--date", "2025-02-01", "--next", name, *args, **kw)

    def test_new_demo_cannot_replace_existing_data(self):
        self.record("saved", "停点")
        saved = self.log.read_bytes()
        r = subprocess.run([sys.executable, DEMO, self.root], capture_output=True)
        self.assertNotEqual(r.returncode, 0)
        self.assertEqual(self.log.read_bytes(), saved)

    def test_prep_is_not_learning(self):
        page = next(self.course.glob("第1章/*.md"))
        page.write_text(page.read_text(encoding="utf-8").replace("基础稿", "已精备"), encoding="utf-8")
        report = self.cli("check", "--publish")
        for s in ("已精备 1/2", "一轮完成 0/2", "独立完整覆盖 | 0/3"):
            self.assertIn(s, report)
        self.assertEqual(self.log.read_bytes(), b"")

    def test_chapter_mismatch_is_atomic(self):
        before = self.report.read_bytes()
        self.record("invalid", "独对", "--q", "Q2", "--by", "批改", error="无法在第1章登记")
        self.assertEqual(self.log.read_bytes(), b"")
        self.assertEqual(self.report.read_bytes(), before)

    def test_resume_by_chapter_and_retries(self):
        self.record("first", "停点")
        self.record("second", "停点", chapter="第2章")
        report = self.record("second", "停点", chapter="第2章")
        self.assertEqual(len(self.log.read_bytes().splitlines()), 2)
        self.assertIn("**第1章**　first", report)
        self.assertIn("**第2章**　second", report)
        self.record("second", "停点", error="同一事件编号")

    def test_demo_hint_and_attempt_do_not_count_as_independent(self):
        for action in ("示范", "提示", "尝试"):
            report = self.record(action, action, "--q", "Q1")
            self.assertIn("独立完整覆盖 | 0/3", report)

    def test_review_preserves_first_answer(self):
        args = ("--q", "Q1", "--by", "批改")
        report = self.record("a", "独错", *args, "--level", "2", "--cause", "单位")
        self.assertIn("独立完整覆盖 | 1/3", report)
        self.assertIn("单位", report.split("## 课末巩固")[1].split("## 待巩固")[0])
        report = self.record("b", "复查", *args)
        self.assertIn("错题关闭 | 1/1", report)
        self.assertIn("首次独做正确 | 0/1", report)

    def test_level_one_requires_second_round(self):
        args = ("--q", "Q1", "--by", "批改")
        self.record("a", "独错", *args, "--level", "1", "--cause", "路线错误")
        self.assertIn("错题关闭 | 0/1", self.record("b", "独对", *args))
        self.assertIn("错题关闭 | 1/1", self.record("c", "独对", *args, rnd=2))

    def test_handwritten_note_guard(self):
        old = self.cli("fingerprint").strip()
        with next(self.course.glob("第1章/*.md")).open("a", encoding="utf-8") as f:
            f.write("保留这段话\n")
        self.cli("check", "--guard", old, "--publish", error="手写批注发生变化")

    def test_manual_report_edits_block_publish(self):
        with self.report.open("a", encoding="utf-8") as f:
            f.write("新增批注\n")
        self.cli("check", "--publish", error="已被手动改动")

    def test_trial_cannot_finish(self):
        for q, chapter in [("Q1", "第1章"), ("Q2", "第2章"), ("Q3", "第1章")]:
            self.record(q, "独对", "--by", "自核", "--q", q, chapter=chapter, rnd=2)
        self.cli("check", "--finish", error="暂不能结清原题")


if __name__ == "__main__":
    unittest.main()
