"""Smoke tests for the prose audit's public command line."""
from pathlib import Path
import os
import subprocess
import sys
import tempfile
import unittest

SCRIPT = (
    Path(__file__).resolve().parents[1]
    / "skills" / "webnovel-anti-ai-craft" / "scripts" / "check_ai_rep.py"
)


class AuditCliTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.path = Path(temp.name)

    def run_cli(self, *args):
        return subprocess.run(
            [sys.executable, str(SCRIPT), *map(str, args)],
            env={**os.environ, "PYTHONIOENCODING": "utf-8"},
            capture_output=True,
            encoding="utf-8",
        )

    def test_help(self):
        result = self.run_cli("--help")
        self.assertEqual(result.returncode, 0)
        self.assertIn("章节文件", result.stdout)
        self.assertEqual(result.stderr, "")

    def test_clean_and_flagged_file(self):
        clean = self.path / "干净章节.txt"
        flagged = self.path / "待修章节.txt"
        clean.write_text("第一章\n他把两张收据叠在一起。\n", encoding="utf-8")
        flagged.write_text("第二章\n他倒吸一口凉气。\n", encoding="utf-8")
        clean_result = self.run_cli(clean)
        self.assertEqual(clean_result.returncode, 0)
        self.assertIn("[PASS]", clean_result.stdout)
        result = self.run_cli(clean, flagged)
        self.assertEqual(result.returncode, 1)
        self.assertIn("[PASS]", result.stdout)
        self.assertIn("[FAIL]", result.stdout)

    def test_missing_and_invalid_files_do_not_stop_other_scans(self):
        bad = self.path / "编码异常.txt"
        clean = self.path / "正常.txt"
        bad.write_bytes(b"\xff")
        clean.write_text("第一章\n她放下笔。\n", encoding="utf-8")
        result = self.run_cli(self.path / "不存在.txt", bad, clean)
        self.assertEqual(result.returncode, 2)
        self.assertIn("不存在.txt", result.stderr)
        self.assertIn("UTF-8", result.stderr)
        self.assertNotIn("Traceback", result.stderr)
        self.assertIn("[PASS]", result.stdout)

    def test_missing_arguments(self):
        result = self.run_cli()
        self.assertEqual(result.returncode, 2)
        self.assertIn("章节文件", result.stderr)


if __name__ == "__main__":
    unittest.main()
