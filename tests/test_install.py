import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


class Installation(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.project = self.root / "Jeu de test"
        self.project.mkdir()
        script = Path(__file__).resolve().parents[1] / "install.py"
        self.script = self.root / "install.py"
        shutil.copyfile(script, self.script)
        path = Path("skills", "level-design-master")
        self.source = self.root / ".agents" / path
        self.codex = self.project / ".agents" / path
        self.claude = self.project / ".claude" / path
        (self.source / "scripts").mkdir(parents=True)
        (self.source / "SKILL.md").write_bytes(b"example")
        (self.source / "scripts/audit.py").write_bytes(b"audit")

    def install(self, *args, ok=True):
        result = subprocess.run(
            [sys.executable, str(self.script), str(self.project), *args],
            capture_output=True, cwd=self.project.parent,
        )
        self.assertEqual(result.returncode, 0 if ok else 1, result.stderr)
        return result.stdout

    def test_both_and_repeat(self):
        self.install()
        for target in (self.codex, self.claude):
            self.assertEqual((target / "scripts/audit.py").read_bytes(), b"audit")
            self.assertEqual((target / "SKILL.md").read_bytes(), b"example")
        self.assertEqual(self.install("--agent", "both").count(b"Identique"), 2)

    def test_dry_run_and_selection(self):
        self.install("--dry-run")
        self.assertFalse(list(self.project.iterdir()))
        self.install("--agent", "claude")
        self.assertTrue(self.claude.is_dir())
        self.assertFalse(self.codex.exists())

    def test_conflict_prevents_both_writes(self):
        self.claude.mkdir(parents=True)
        custom = self.claude / "SKILL.md"
        custom.write_bytes(b"custom")
        self.install(ok=False)
        self.assertFalse((self.project / ".agents").exists())
        self.assertEqual(custom.read_bytes(), b"custom")

    def test_extra_file_is_preserved(self):
        self.install("--agent", "codex")
        extra = self.codex / "notes.md"
        extra.write_bytes(b"custom")
        self.install(ok=False)
        self.assertEqual(extra.read_bytes(), b"custom")
        self.assertFalse(self.claude.exists())

    def test_missing_project(self):
        self.project.rmdir()
        self.install(ok=False)
        self.assertFalse(self.project.exists())

    def test_symlink(self):
        outside = self.root / "outside"
        outside.mkdir()
        link = self.project / ".claude"
        try:
            link.symlink_to(outside, target_is_directory=True)
        except OSError as exc:
            if sys.platform != "win32" or not shutil.which("powershell.exe"):
                self.skipTest(str(exc))
            # Une jonction Windows fonctionne aussi sans le privilège de lien symbolique.
            subprocess.run(
                ["powershell.exe", "-NoProfile", "-NonInteractive", "-Command",
                 "New-Item -ItemType Junction -Path $env:LINK_PATH -Target $env:OUTSIDE_PATH -ErrorAction Stop"],
                env=dict(os.environ, LINK_PATH=str(link), OUTSIDE_PATH=str(outside)),
                check=True, capture_output=True,
            )
        self.install(ok=False)
        self.assertFalse(self.codex.exists())
        self.assertFalse(list(outside.iterdir()))


if __name__ == "__main__":
    unittest.main()
