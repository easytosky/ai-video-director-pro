"""Run with python -m unittest discover -s tests. Never write to real skill roots."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
NAME = "ai-video-director-pro"


class Installation(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix="director-test-")
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name).resolve() / "空白 用户"
        self.home.mkdir()
        self.env = {k: v for k, v in os.environ.items()
                    if not k.startswith(("CODEX_", "WORKBUDDY_", "ANTIGRAVITY_", "DIRECTOR_"))}
        self.env.update(HOME=str(self.home), USERPROFILE=str(self.home),
                        PATH=str(self.home), ProgramFiles=str(self.home))
        self.skills = self.home / ".agents/skills"

    def launch(self, *args, source=ROOT, success=True):
        proc = subprocess.run([sys.executable, "-B", "-X", "utf8", source / "install.py", *args],
                              env=self.env, cwd=self.home, capture_output=True, encoding="utf8", timeout=120)
        self.assertEqual(proc.returncode == 0, success, proc.stdout + proc.stderr)
        if success:
            path = sorted((self.home / ".ai-video-director/reports").glob("*.json"))[-1]
            report = json.loads(path.read_text("utf8"))
            self.assertTrue(report["checks"]["core"]["ok"])
            self.assertEqual(report["status"], "partial")
            self.assertIn("video", report["skipped"])
            return report

    def test_auto_repeat_and_missing_tools(self):
        self.launch()
        entry = self.skills / NAME / "SKILL.md"
        mtime = entry.stat().st_mtime_ns
        self.launch("--client", "codex", "--upgrade")
        self.assertEqual(entry.stat().st_mtime_ns, mtime)
        self.assertEqual(len(list(self.skills.glob("*/SKILL.md"))), 3)

    def test_workbuddy_preserve_conflicting_dependency(self):
        self.skills = self.home / ".workbuddy/skills"
        conflict = self.skills / "nano-code2video/scripts/studio.py"
        conflict.parent.mkdir(parents=True)
        conflict.write_text("raise SystemExit(87)", encoding="utf8")
        report = self.launch()
        self.assertIn("vendor", Path(report["checks"]["core"]["detail"]["Nano"]).parts)
        self.assertEqual(conflict.read_text(), "raise SystemExit(87)")

    def test_antigravity_and_ambiguous_selection(self):
        (self.home / ".gemini/config").mkdir(parents=True)
        self.launch()
        self.assertTrue((self.home / ".gemini/config/skills" / NAME / "SKILL.md").exists())
        (self.home / ".workbuddy").mkdir()
        self.launch(success=False)
        self.assertFalse((self.home / ".workbuddy/skills").exists())

    def test_preserve_custom_director(self):
        custom = self.skills / NAME / "SKILL.md"
        custom.parent.mkdir(parents=True)
        custom.write_text("private", encoding="utf8")
        self.launch("--upgrade", success=False)
        self.assertEqual(custom.read_text(), "private")
        self.assertEqual(list(self.skills.iterdir()), [custom.parent])

    def test_corrupt_package(self):
        source = self.home / "download"
        shutil.copytree(ROOT, source, ignore=shutil.ignore_patterns(".git", "__pycache__", "node_modules", ".venv"))
        (source / "vendor/nano-code2video/scripts/studio.py").write_bytes(b"bad")
        self.launch(source=source, success=False)
        self.assertFalse(self.skills.exists())


if __name__ == "__main__":
    unittest.main()
