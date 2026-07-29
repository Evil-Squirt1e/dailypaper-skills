import json
import subprocess
import tempfile
import unittest
from pathlib import Path


REPOSITORY_ROOT = Path(__file__).resolve().parents[1]
INSTALLER = REPOSITORY_ROOT / "scripts" / "install-windows.ps1"
CORE_TARGETS = (
    "_shared",
    "daily-papers",
    "daily-papers-fetch",
    "daily-papers-review",
    "daily-papers-notes",
    "paper-reader",
    "generate-mocs",
)


class WindowsInstallerTests(unittest.TestCase):
    def setUp(self):
        self.temporary_directory = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary_directory.name)
        self.vault = self.root / "含 空格的 Vault"
        self.codex_home = self.root / "Codex Home 测试"
        self.vault.mkdir()

    def tearDown(self):
        self.temporary_directory.cleanup()

    def run_installer(self, vault=None):
        return subprocess.run(
            [
                "powershell.exe",
                "-NoProfile",
                "-ExecutionPolicy",
                "Bypass",
                "-File",
                str(INSTALLER),
                "-VaultPath",
                str(vault or self.vault),
                "-CodexHome",
                str(self.codex_home),
            ],
            cwd=REPOSITORY_ROOT,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            check=False,
        )

    def assert_installer_succeeded(self, result):
        self.assertEqual(
            result.returncode,
            0,
            f"stdout:\n{result.stdout}\nstderr:\n{result.stderr}",
        )

    def test_first_install_copies_all_skills_and_writes_local_config(self):
        result = self.run_installer()

        self.assert_installer_succeeded(result)
        installed_skills = self.codex_home / "skills"
        source_directories = {
            path.name for path in (REPOSITORY_ROOT / "skills").iterdir() if path.is_dir()
        }
        installed_directories = {
            path.name for path in installed_skills.iterdir() if path.is_dir()
        }
        self.assertTrue(source_directories.issubset(installed_directories))
        for target in CORE_TARGETS:
            if target != "_shared":
                self.assertTrue((installed_skills / target / "SKILL.md").is_file())

        config_path = installed_skills / "_shared" / "user-config.local.json"
        config_bytes = config_path.read_bytes()
        self.assertFalse(config_bytes.startswith(b"\xef\xbb\xbf"))
        self.assertEqual(
            json.loads(config_bytes.decode("utf-8")),
            {"paths": {"obsidian_vault": str(self.vault.resolve())}},
        )
        self.assertFalse((self.codex_home / "skill-backups").exists())

    def test_second_install_backs_up_and_replaces_managed_target(self):
        first_result = self.run_installer()
        self.assert_installer_succeeded(first_result)
        marker = self.codex_home / "skills" / "daily-papers" / "local-marker.txt"
        marker.write_text("restore me", encoding="utf-8")

        second_result = self.run_installer()

        self.assert_installer_succeeded(second_result)
        backup_root = self.codex_home / "skill-backups"
        backups = list(backup_root.glob("dailypaper-skills-*"))
        self.assertEqual(len(backups), 1)
        self.assertEqual(
            (backups[0] / "daily-papers" / marker.name).read_text(encoding="utf-8"),
            "restore me",
        )
        self.assertFalse(marker.exists())
        self.assertTrue(
            (self.codex_home / "skills" / "daily-papers" / "SKILL.md").is_file()
        )
        self.assertFalse((backups[0] / "github-trending").exists())

    def test_missing_vault_fails_without_creating_codex_home(self):
        missing_vault = self.root / "不存在的 Vault"
        result = self.run_installer(missing_vault)

        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Vault path does not exist", result.stderr)
        self.assertFalse(self.codex_home.exists())


if __name__ == "__main__":
    unittest.main()
